"""Genera `docs/ESTADO_REAL.md`: una sola página que dice qué es real y qué no (idea de `HONEST_STATUS.md` de antenna-forge),
y la tabla de tipos de los dos README (entre las marcas `tipos:inicio` y `tipos:fin`).

Uso (desde la raíz):
    python herramientas/estado_real.py            reescribe los tres archivos
    python herramientas/estado_real.py --ver      lo escribe en la salida estándar

La tabla de tipos sale de `antenas/problemas.ESTADO` (la misma fuente que la interfaz y los README), así que no se
desfasa: `pruebas/test_estado_real.py` falla si el archivo no coincide con lo que genera esto. El texto de las
secciones fijas se mantiene aquí: al cambiar lo medido, los límites o las comprobaciones, editarlo en este archivo y volver a ejecutarlo.
"""
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

RUTA = os.path.join(RAIZ, 'docs', 'ESTADO_REAL.md')
READMES = {'es': os.path.join(RAIZ, 'README.md'), 'en': os.path.join(RAIZ, 'README.en.md')}
MARCAS = ('<!-- tipos:inicio (lo escribe herramientas/estado_real.py) -->', '<!-- tipos:fin -->')
SIMBOLO = {'medida': '📏', 'validada': '✅', 'parcial': '⚠️', 'pendiente': '🧪', 'no_funciona': '❌'}

MEDIDO = [
    'Seis antenas de 2,4 GHz y dos cupones de εr, fabricados en JLCPCB (FR4 de 1,6 mm) y medidos con el NanoVNA el 22-11 y el 28-11. Tres antenas adaptan en toda la banda ISM, dos solo en parte y una no adapta.',
    'Solo se ha medido la adaptación (S11). **La ganancia, la eficiencia y el diagrama son siempre de simulación.**',
    'No se ha fabricado ninguna placa del generador a 868 MHz, a 5,8 GHz ni en PTFE.',
    'εr del FR4: sin cerrar. Los cupones dan 4,2–4,55 comparando con la simulación 3D y 4,9–5,0 con fórmulas cuasiestáticas; el generador usa 4,5.',
    'Fuera del generador: una Yagi comercial (mínimo a 2344 MHz), una antena comercial de 868 MHz y un latiguillo RG178.',
]

# (placa, simulado, medido, desvío del mínimo, peor S11 en 2400–2483,5 MHz, ¿cubre la ISM?). Detalle en docs/desarrollo/placas_pedidas_2G4.md
PLACAS = [
    ('Monopolo de Sierpinski', '2476 MHz', '2502 MHz, −34 dB', '+1,0 %', '−20 dB', 'Sí'),
    ('Dipolo recto con coaxial', '2464 MHz', '2542 MHz, −33 dB', '+3,2 %', '−14 dB', 'Sí'),
    ('Monopolo de Koch con puentes (abiertos)', 'banda 2181–2484 MHz', 'banda 2317–≥ 2700 MHz', '~+6 % (borde bajo)', '−11 dB', 'Sí'),
    ('Yagi recta de 2 directores', '2447 MHz, 166 MHz de banda', '2534 MHz, −12 dB, 101 MHz', '+3,6 %', '−8 dB', 'No: 2481–2582 MHz'),
    ('Parche rectangular con ranura', '2438 MHz, 41 MHz de banda', '2419 MHz, −12 dB, 21 MHz', '−0,8 %', '−4 dB', 'No: 2408–2430 MHz'),
    ('J-pole de Koch', '2460 MHz, −11 dB', 'no adapta (−0,3 a −1,5 dB)', '—', '−0,3 dB', 'No'),
]

LIMITES = [
    '**Unión soldada de la colineal modular**: no está simulada (la cadena se simula como una pieza) ni medida; la cola de milano no se ha probado en una placa real '
    'y no se ha consultado a JLC el ancho mínimo de las ranuras fresadas.',
    '**Colineal modular a 868 MHz**: sin centrar (resuena a 1034 MHz); solo está centrada a 2,4 GHz.',
    '**Red de adaptación en π**: −38 dB por circuito frente a −10 dB en la FDTD con los mismos componentes (F4.1 sin resolver). Se fía más de la FDTD.',
    '**Bibandas** (`multibanda` = 1 en J-pole e IFA): dependen de la malla; ninguna cumple −8 dB en las dos bandas con tres pasos de malla distintos.',
    '**Importación de placas KiCad** y **zona de exclusión de la huella integrada**: sin probar con una placa real ni con KiCad con interfaz.',
    '**εr del FR4 de 4 capas** (4,4 de la calculadora de JLC, la web de JLC da 4,6): por comprobar.',
    '**Parches**: la banda en FR4 de 1,6 mm (40–80 MHz en simulación, 21 MHz en la placa medida) no cubre los 83,5 MHz de la ISM; la eficiencia ronda el 50 %. '
    'El PTFE la sube al ~90 % y la ganancia de ~3,5 a ~7 dBi, pero no ensancha la banda.',
    '**Dependencia de la malla**: la frecuencia simulada se mueve un 2–4 % con el paso. La mayoría de los tipos validados están comprobados con una sola malla o dos; lo dice su comentario cuando importa.',
    '**Antenas sin masa** (dipolos, J-pole): el cable forma parte de la antena. Es la explicación más probable de la J-pole de Koch que no adapta, sin demostrar.',
    '**5,8 GHz**: 13 tipos adaptan en simulación con el diseño centrado; las estimaciones de tamaño no están calibradas a esa frecuencia.',
    '**Marcas y puentes de ajuste**: en el Koch medido, cerrar un puente baja la frecuencia un 2–3 %, menos de la mitad de lo que calcula el programa.',
    '**Eficiencia y ganancia de la colineal modular en FR4**: no suben con más de 4 módulos (en RO4350B sí).',
    '**Antena de chip** (F3.8): sin modelo del fabricante; no se ha simulado.',
]

COMPROBACIONES = [
    '`python -m pytest pruebas` (sin openEMS, ~1 min): geometría, exportación, tamaños iniciales, idiomas, método de momentos de hilos, '
    'optimización, y `pruebas/test_verdad.py` (el generador frente a fórmulas de libro: microstrip de Hammerstad, dipolo, monopolo y parche por el modelo de la cavidad).',
    '`python herramientas/comprobar_tipos.py` (minutos, KiCad): genera y exporta los tipos a 868 y 2441,75 MHz en FR4 y pasa el DRC. Va en la CI. Con `--sustrato` lo hace en otro material (en PTFE no va en la CI).',
    '`python herramientas/verdad.py` (openEMS, minutos): simula un dipolo, un monopolo y un parche y los compara con el libro. **No** va en la CI; se pasa antes de una release.',
    '`herramientas/validar_lote`, `barrido.py` y `campana.py`: las simulaciones de validación de cada tipo; los resultados están en `docs/desarrollo/barridos_gpu.md`, `resultados_07-11.md` y `campana_18-22-12.md`.',
    'La simulación nunca devuelve un resultado analítico si falla: `simular` lanza el error, y los avisos (η < 10 %, S11 plano, malla sensible) salen en el resultado.',
]


def generar():
    from antenas import problemas, tipos
    por_estado = {est: [] for est in problemas.ESTADO_TEXTO}
    for clave, (est, texto) in problemas.ESTADO.items():
        por_estado[est].append((tipos.CATALOGO[clave].nombre if clave in tipos.CATALOGO else clave, clave, texto))
    sin_estado = [c for c in tipos.CATALOGO if c not in problemas.ESTADO]
    L = ['# Estado real de Chirptenna', '',
         '*Archivo generado por `herramientas/estado_real.py` a partir de `antenas/problemas.ESTADO`; no se edita a mano.*', '',
         '## Qué está medido', '']
    L += [f'- {t}' for t in MEDIDO]
    L += ['', '| Placa (2,4 GHz) | Simulado | Medido | Desvío | Peor S11 en la ISM | ¿≤ −10 dB en toda la ISM? |', '|---|---|---|---|---|---|']
    L += ['| ' + ' | '.join(f) + ' |' for f in PLACAS]
    n = len(problemas.ESTADO)
    L += ['', '## Tipos de antena', '',
          f'{n} tipos: **{len(por_estado["medida"])} medidos**, **{len(por_estado["validada"])} validados en simulación**, {len(por_estado["parcial"])} con la banda incompleta, '
          f'{len(por_estado["pendiente"])} pendientes de validación y {len(por_estado["no_funciona"])} que no funcionan.', '',
          '- **Medida**: hay una placa fabricada y medida con S11 ≤ −10 dB en toda la banda.',
          '- **Validada en simulación**: openEMS la da adaptada (S11 ≤ −10 dB en toda la banda) y radiando; no significa medida.',
          '- **Banda incompleta**: adapta y radia, pero solo en parte de la banda (medido o simulado).',
          '- **Pendiente**: sin simular, con pocas simulaciones o con algo importante sin resolver.',
          '- **No funciona**: simulada; no adapta, no radia o no hace lo que promete.', '']
    for est, titulo in (('medida', 'Medidos'), ('validada', 'Validados en simulación'), ('parcial', 'Con la banda incompleta'),
                        ('pendiente', 'Pendientes de validación'), ('no_funciona', 'No funcionan')):
        L += [f'### {titulo}', '', '| Tipo | Clave | Estado |', '|---|---|---|']
        L += [f'| {nom} | `{clave}` | {texto} |' for nom, clave, texto in sorted(por_estado[est])]
        L.append('')
    if sin_estado:
        L += ['### Sin estado asignado (cuentan como pendientes)', ''] + [f'- `{c}`' for c in sin_estado] + ['']
    L += ['## Límites conocidos', ''] + [f'- {t}' for t in LIMITES]
    L += ['', '## Cómo se comprueba', ''] + [f'- {t}' for t in COMPROBACIONES]
    return '\n'.join(L) + '\n'


def tabla_readme(idioma):
    """Tabla de tipos de un README, por grupos de la galería, con los textos de la interfaz en ese idioma."""
    from antenas import guia, i18n, problemas, tipos
    antes = i18n.idioma()
    i18n.fijar_idioma(idioma)
    try:
        tr = i18n.tr
        L = [MARCAS[0], '', ' · '.join(f'{SIMBOLO[e]} {tr(t)}' for e, t in problemas.ESTADO_TEXTO.items())]
        for grupo, titulo, _ in guia.GRUPOS:
            claves = [c for c in tipos.CATALOGO if guia.TIPOS[c][0] == grupo]
            claves.sort(key=lambda c: list(SIMBOLO).index(problemas.estado(c)[0]))
            if claves:
                L += ['', f'### {tr(titulo)}', '', '| | ' + {'es': 'Tipo | Estado', 'en': 'Type | Status'}[idioma] + ' |', '|---|---|---|']
                L += [f'| {SIMBOLO[problemas.estado(c)[0]]} | {tr(tipos.CATALOGO[c].nombre)} | {tr(problemas.ESTADO[c][1])} |' for c in claves]
        return '\n'.join(L + ['', MARCAS[1]])
    finally:
        i18n.fijar_idioma(antes)


def poner_tabla(texto, idioma):
    """El README con su tabla de tipos al día (lo de fuera de las marcas no se toca)."""
    ini, fin = (texto.index(m) for m in MARCAS)
    return texto[:ini] + tabla_readme(idioma) + texto[fin + len(MARCAS[1]):]


def main():
    texto = generar()
    if '--ver' in sys.argv:
        sys.stdout.reconfigure(encoding='utf-8')
        print(texto)
        return
    with open(RUTA, 'w', encoding='utf-8', newline='\n') as f:
        f.write(texto)
    print('escrito', RUTA)
    for idioma, ruta in READMES.items():
        with open(ruta, encoding='utf-8') as f:
            readme = f.read()
        with open(ruta, 'w', encoding='utf-8', newline='\n') as f:
            f.write(poner_tabla(readme, idioma))
        print('tabla de tipos al día en', ruta)


if __name__ == '__main__':
    main()
