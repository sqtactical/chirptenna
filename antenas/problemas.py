"""Problemas conocidos de cada tipo de antena (lo encontrado al simular), para avisar en la interfaz.

`problemas(clave, parametros, f_MHz)` devuelve [(nivel, texto)] con nivel en
{'grave', 'aviso', 'info'}: 'grave' = con esta configuración no ha funcionado bien en simulación;
'aviso' = funciona con limitaciones; 'info' = dato útil o falta validarlo. Mantener al día con README.md /
README.en.md («Problemas conocidos») y con las lecciones de CLAUDE.md.
"""
from .i18n import tr

# Tipos validados en simulación también a 868 MHz (el resto solo a 2,4 GHz)
VALIDADOS_868 = {'monopolo_recto', 'monopolo_meandro', 'monopolo_koch', 'monopolo_sierpinski', 'jpole', 'jpole_koch', 'dipolo', 'dipolo_bowtie',
                 'yagi_boom', 'colineal_franklin', 'ifa', 'pifa', 'dipolo_sleeve', 'yagi_supergain'}
# Tipos que en FR4 llegan a −10 dB en toda la banda de 5,8 GHz en simulación (con el diseño centrado)
SIMULADOS_58 = {'monopolo_recto', 'monopolo_meandro', 'monopolo_koch', 'monopolo_sierpinski', 'parche_rectangular', 'ifa', 'pifa', 'dipolo_sleeve', 'vivaldi',
                'colineal_dipolos', 'yagi_boom', 'dipolo', 'dipolo_bowtie'}

# Estado de cada tipo para el selector, la galería, los README y docs/ESTADO_REAL.md: (estado, comentario breve). Estados:
#   'medida'       hay una placa fabricada y medida con el NanoVNA que da S11 ≤ −10 dB en toda la banda (solo S11: ni ganancia ni eficiencia)
#   'validada'     en simulación, S11 ≤ −10 dB en toda la banda objetivo (en 2,4 GHz, 2400–2483,5 MHz) y radiando hacia donde debe
#   'parcial'      adapta y radia, pero solo en parte de la banda (medido o simulado)
#   'pendiente'    sin simular, con una simulación suelta o con algo importante sin resolver
#   'no_funciona'  simulado: no adapta, no radia o no hace lo que promete
# Las ganancias son ganancia (con pérdidas), no directividad. Mantener al día con FIJOS; al cambiarlo, `herramientas/estado_real.py`.
ESTADO = {
    'monopolo_recto': ('validada', 'Validada en simulación (de 868 MHz a 5,8 GHz)'),
    'monopolo_meandro': ('validada', 'Validada en simulación (de 868 MHz a 5,8 GHz)'),
    'monopolo_koch': ('medida', 'Fabricado y medido a 2,4 GHz (28-11): S11 ≤ −11 dB en toda la banda ISM; resuena algo más alto que en simulación. Simulado de 868 MHz a 5,8 GHz'),
    'monopolo_hilbert': ('no_funciona', 'No funciona sin red en π'),
    'monopolo_flecha': ('validada', 'Validada en simulación a 2,4 GHz con la iteración 1 (las iteraciones 2 y 3 no adaptan)'),
    'monopolo_sierpinski': ('medida', 'Fabricado y medido a 2,4 GHz (22-11): 2502 MHz, +1,0 % sobre lo simulado, y S11 ≤ −20 dB en toda la banda ISM. Simulado de 868 MHz a 5,8 GHz'),
    'parche_rectangular': ('parcial', 'Fabricado y medido a 2,4 GHz (28-11): 2419 MHz, −0,8 % sobre lo simulado, pero con 21 MHz de banda no cubre la ISM. A 5,8 GHz con ranura sí adapta (solo simulado)'),
    'parche_minkowski': ('parcial', 'Simulado a 2,4 GHz: adapta en ~40 MHz con η ~33 % en FR4; en PTFE η 89 % pero no adapta (−3,4 dB)'),
    'parche_circular': ('no_funciona', 'No adapta ni da polarización circular en simulación (FR4: −4 a −6 dB, razón axial ≥ 6 dB; PTFE: −3,7 dB)'),
    'parche_ranura': ('no_funciona', 'No adapta en simulación: −4,1 dB en FR4 (η 29 %) y −1,5 dB en PTFE (η 83 %)'),
    'parche_apilado': ('parcial', 'Simulado a 2,4 GHz: en PTFE adapta de 2425 a 2465 MHz (7,3 dBi, η 91 %), sin cubrir la ISM; en FR4 no adapta (−2,8 dB)'),
    'ifa': ('validada', 'Validada en simulación (de 868 MHz a 5,8 GHz en FR4; en PTFE a 2,4 GHz, −19 dB)'),
    'pifa': ('validada', 'Validada en simulación (868 MHz, 1,2, 2,4 y 5,8 GHz en FR4; en PTFE a 2,4 GHz, −17 dB)'),
    'dipolo_sleeve': ('validada', 'Validada en simulación (de 868 MHz a 5,8 GHz)'),
    'vivaldi': ('validada', 'Validada en simulación (2,4 GHz en dos perfiles, banda ancha y alta ganancia; 5,8 GHz)'),
    'colineal_dipolos': ('validada', 'Validada en simulación (2,4 GHz)'),
    'yagi_koch': ('pendiente', 'Con Koch (por defecto) radia hacia atrás. Recta (iteración 0) y optimizada: −9,7 dB y 6,8 dBi en FR4, −11,5 dB y 7,7 dBi en PTFE, con una sola malla'),
    'yagi_boom': ('parcial', 'Fabricada y medida a 2,4 GHz (22-11, recta): 2534 MHz, +3,6 % sobre lo simulado, y −8 dB en la parte baja de la ISM. En simulación adapta a 868 MHz, 2,4 y 5,8 GHz (en PTFE, −19 dB y 5,8 dBi)'),
    'array_parches': ('pendiente', 'Sin terminar de validar: en FR4 resuena un 16 % baja con η ~22 %; en PTFE solo hay un punto, sin centrar (−0,1 dB)'),
    'panel_dipolos': ('validada', 'Validada en simulación (2×2 con dipolos o Sierpinski, 2,4 GHz)'),
    'dipolo': ('medida', 'Fabricado y medido a 2,4 GHz (28-11, recto con coaxial): 2542 MHz, +3,2 % sobre lo simulado, y S11 ≤ −13 dB en toda la banda ISM. Simulado de 868 MHz a 5,8 GHz'),
    'dipolo_bowtie': ('validada', 'Validada en simulación (bowtie y bowtie de Sierpinski; de 868 MHz a 5,8 GHz)'),
    'colineal_coco': ('no_funciona', 'No adapta bien ni radia con eficiencia en FR4 (−4 dB, η 24–35 %)'),
    'colineal_franklin': ('parcial', 'Simulada a 2,4 GHz: adapta en 62 MHz, sin cubrir la ISM, y con poca ganancia (~2,8 dBi)'),
    'jpole': ('validada', 'Validada en simulación (de 868 MHz a 2,4 GHz; a 2,4 GHz, justa: de −6 a −12 dB según la malla). Sin masa: el cable influye'),
    'bucle': ('pendiente', 'Simulado (868 MHz y 2,4 GHz): adapta con la red en L calculada; η ~40–50 %, banda estrecha'),
    'jpole_koch': ('pendiente', 'La placa de 2,4 GHz, fabricada y medida (28-11), no adapta (−0,3 a −1,5 dB). Hay diseños optimizados solo simulados. A 868 MHz y 1,2 GHz adapta en simulación'),
    'array_fase': ('no_funciona', 'Simulado (17-11): sin desfase adapta (−12 dB, 3,3 dBi), pero el retardo no inclina el haz y lo desadapta'),
    'dipolo_bigotes': ('validada', 'Validada en simulación con varias mallas a 2,4 GHz (FR4, −17 a −27 dB; PTFE, −20 a −25 dB); en PTFE, también a 868 MHz y 5,8 GHz'),
    'superdirectiva': ('validada', 'Validada en simulación a 2,4 GHz: en FR4 −13,6 dB, 5,3 dBi y haz hacia −y; en PTFE −10 a −18 dB según la malla, 4,5 dBi y haz hacia +y'),
    'yagi_supergain': ('validada', 'Validada en simulación: a 2,4 GHz −12,5 dB, 5,3 dBi, η 90 %; a 868 MHz −24 dB, 5,2 dBi. A 5,8 GHz el haz sale hacia atrás'),
    'huygens_planar': ('validada', 'Validada en simulación a 2,4 GHz con el bucle parásito: FR4 −12 dB, 4,0 dBi, η 91 %; PTFE −12 a −18 dB, 3,4 dBi. El bucle conectado no funciona'),
    'bucles_superdirectivos': ('no_funciona', 'Simulada (06-12): R de entrada de 2–9 Ω, no adapta'),
    'array_superdirectivo': ('validada', 'Validada en simulación a 2,4 GHz solo con reflector y 4 dipolos en PTFE de 1,52 mm: −11 dB, 11,7 dBi, η 97 %. En FR4, 8 dBi y η 61 %; sin reflector no funciona'),
    'dipolo_plegado': ('validada', 'Validada en simulación a 2,4 GHz en FR4 (−14 dB, 2,0 dBi, η 89 %); en PTFE se queda en −9,2 dB a 2,4 GHz y adapta a 868 MHz (−12 dB)'),
    'moxon': ('pendiente', 'Simulado a 2,4 GHz: con los valores por defecto −3,6 dB; optimizado a mano −16,9 dB, 5,6 dBi, F/B 19 dB con tres mallas. Los valores por defecto aún no son los optimizados. En PTFE no adapta (−4,3 dB)'),
    'lpda': ('validada', 'Validada en simulación a 2,4 GHz: FR4 −16,6 dB, 6,9 dBi, η 84 %; PTFE −17 a −27 dB con tres mallas, 7,0–7,5 dBi'),
    'antena_ranura': ('pendiente', 'Simulada a 2,4 GHz en FR4: optimizada llega a −24,7 dB en toda la ISM (4,8 dBi, η 73 %, una sola malla), pero los valores por defecto aún no son esos. En PTFE no adapta (−3,7 dB)'),
    'espiral': ('pendiente', 'Simulada a 2,4 GHz (24-11): radio de 27,7 mm, razón axial 0,9 dB, η 86 %; adapta con una bobina en serie de 3,5 nH (−19,8 dB por circuito, sin comprobar en FDTD ni medido)'),
    'torniquete': ('pendiente', 'Simulado a 2,4 GHz: adapta (FR4 −17 dB; PTFE −16 a −24 dB con tres mallas), pero la razón axial es de 9–13 dB: no da polarización circular'),
    'monopolo_uwb': ('parcial', 'Simulado: a 2,4 GHz −18 dB, 3,2 dBi, η 97 %; en banda ancha se queda en −8,6 dB entre 5 y 8 GHz'),
    'uwb_cpw': ('pendiente', 'Recién añadido, sin simular ni validar: falta el puerto coplanar en el simulador'),
    'parche_cp': ('no_funciona', 'No adapta: a 2,4 GHz −1,2 dB (η 7,5 %); centrado en GNSS L1 (24-11) −5,4 dB, Z ≈ 20 Ω, η 26 % y razón axial de 10 dB. La alimentación por dos bordes está por revisar'),
    'array_serie': ('pendiente', 'Simulado a 2,4 GHz: en FR4 adapta (−15,8 dB) pero con η 32 %; en PTFE de 1,65 mm, −10,5 dB justos, 9,8 dBi y η 90 %, con el haz a 24° y una sola malla'),
    'antena_siw': ('no_funciona', 'Simulada a 2,4 GHz: en FR4 adapta pero con η 12 %; en PTFE η 78 % y 7,7 dBi, pero no adapta (−2,1 dB)'),
    'bobina_nfc': ('pendiente', 'Cálculo con la fórmula de Mohan (02-12), sin simular ni medir; Q y capacidad parásita orientativas'),
    'etiqueta_uhf': ('pendiente', 'Recién añadida (02-12): geometría y figura de mérito, sin simular ni medir'),
    'diedro': ('pendiente', 'Simulado a 2,4 GHz con una sola malla (alas de 15 a 40°: −16 a −20 dB, 2,4–2,8 dBi); la unión soldada no está modelada'),
    'reflector_esquina': ('pendiente', 'Una sola simulación a 2,4 GHz, con 90° (−14 dB, 11 dBi, η 95 %); falta repetirla con otras mallas'),
    'yagi_bibanda': ('no_funciona', 'Simulada (24-11): a 5,8 GHz adapta (−10,5 a −20,5 dB) pero a 2,4 GHz no (−1,7 dB en 9 variantes): el tramo de línea hasta el dipolo alto hace de stub sobre el bajo'),
    'yagi_cruz': ('pendiente', 'Solo geometría y vista 3D: dos placas con dos conectores, no se simula desde la interfaz'),
    'helice_normal': ('pendiente', 'Simulada a 2,4 GHz sin centrar: no adapta (−2 a −6 dB)'),
    'helice_cuadrifilar': ('pendiente', 'Solo geometría, vista 3D y tira de flex: no se simula desde la interfaz'),
    # Parches con alimentación por sonda y antenas pequeñas (tipos de RFLab; simulados a 2,4 GHz, sin medir). En FR4 de 1,6 mm la banda de un
    # parche (40–80 MHz) no llega a los 83,5 MHz de la ISM; los barridos RF5 del parche en E, el gap y el casi cuadrado se evaluaron en 20 MHz.
    'parche_sonda': ('parcial', 'Simulado a 2,4 GHz en FR4: adapta de 2422 a 2487 MHz (−17,6 dB, 3,5 dBi, η 52 %), sin cubrir toda la ISM; en PTFE no adapta'),
    'parche_disco': ('parcial', 'Simulado a 2,4 GHz en FR4: adapta de 2401 a 2465 MHz (−20,5 dB, 2,9 dBi, η 49 %), sin cubrir toda la ISM; en PTFE no adapta'),
    'parche_cp_truncado': ('parcial', 'Simulado a 2,4 GHz en FR4: adapta de 2421 a 2533 MHz (−13,0 dB, 3,4 dBi, η 52 %), circular a derechas con razón axial de 2,7 dB; el corte es crítico. En PTFE no adapta'),
    'parche_casi_cuadrado': ('validada', 'Validada en simulación a 2,4 GHz en FR4, con una sola malla: banda 2380–2538 MHz, circular a izquierdas con razón axial de 3,3 dB, 3,1 dBi, η 50 %. En PTFE no adapta (−6,4 dB)'),
    'parche_triangular': ('parcial', 'Simulado a 2,4 GHz en FR4: adapta de 2393 a 2456 MHz (−15,0 dB, 2,5 dBi, η 47 %), sin cubrir toda la ISM; en PTFE no adapta'),
    'parche_corto': ('no_funciona', 'Simulado a 2,4 GHz: en FR4 adapta en ~40 MHz pero casi no radia (η 32 %, −0,4 dBi); en PTFE η 90 % pero no adapta (−2,7 dB)'),
    'parche_gap': ('parcial', 'Simulado a 2,4 GHz: en PTFE de 1,52 mm adapta en 40–70 MHz según la malla (7,7 dBi, η 93 %, haz a 15°), sin cubrir toda la ISM; en FR4 η 37 %'),
    'parche_e': ('parcial', 'Simulado a 2,4 GHz en FR4: adapta de 2421 a 2482 MHz (−19 dB, 3,8 dBi, η 54 %), sin cubrir toda la ISM; en PTFE, −7,5 dB en el peor punto, 7 dBi y η 94 %'),
    'parche_u': ('no_funciona', 'No adapta en simulación: −5,6 dB en FR4 de 1,6 mm y −4,8 dB en PTFE (η 92 %, 6,5 dBi)'),
    'ranura_anular': ('no_funciona', 'No adapta en simulación (−5,6 dB en FR4 y −5,0 dB en PTFE), aunque radia bien (~4 dBi, η ≥ 90 %)'),
    'ila': ('validada', 'Validada en simulación a 2,4 GHz en FR4: −17,2 dB, banda 2295–2678 MHz, 2,4 dBi, η 94 %. En PTFE se queda en −7,4 dB'),
    'mifa': ('validada', 'Validada en simulación a 2,4 GHz en FR4: −15,3 dB, banda 2272–2741 MHz, 2,5 dBi, η 89 %. En PTFE no adapta (−3 dB)'),
    'monopolo_bibanda': ('parcial', 'Simulado: la banda de 2,4 GHz va (FR4, −10 a −13 dB con cuatro mallas), pero la de 5–6 GHz no (−3 dB): todavía no es de dos bandas'),
}
ESTADO_TEXTO = {'medida': 'Medida', 'validada': 'Validada en simulación', 'parcial': 'Banda incompleta', 'pendiente': 'Pendiente de validación',
                'no_funciona': 'No funciona'}


def estado(clave):
    """(estado, comentario) del tipo; los tipos nuevos sin entrada cuentan como pendientes de validación."""
    return ESTADO.get(clave, ('pendiente', tr('Pendiente de validación')))

# Problemas que no dependen de los parámetros
FIJOS = {
    'dipolo_bigotes': [
        ('aviso', 'Sin medir. Los valores por defecto (5 bigotes, abanico de 22,6°, curvatura de 77,5°, bigote exterior al 88 %) son los del mejor diseño simulado a 2,4 GHz en FR4 con pista de 2,3 mm; '
                  'a otra banda o sustrato hay que centrar simulando. Con 5 bigotes por lado los vecinos se acoplan y la frecuencia se mueve.'),
    ],
    'superdirectiva': [
        ('aviso', 'Simulada a 2,4 GHz en FR4 (07-12): con los valores por defecto (carga inductiva de +60 Ω, parásito al 80 %, separación de 30 mm) el parásito hace de reflector y el haz sale hacia −y '
                  '(hacia el lado opuesto a él): −24,7 dB en el centro, 5,3 dBi, η 86 % con malla de 0,25 mm. Con malla de 0,2 mm la bobina concentrada hace divergir la simulación: tomar con cautela cualquier valor fino. '
                  'Con la carga capacitiva el haz sale hacia +y, con menos ganancia.'),
        ('aviso', 'El componente de carga se simula como elemento concentrado: la FDTD no es fiable con C ≥ 2 pF ni L < 1 nH (lección 77). Una tolerancia de ±10 % '
                  'en su valor casi no mueve la ganancia, pero el cobre del hueco y la soldadura sí cuentan.'),
    ],
    'yagi_supergain': [
        ('aviso', 'Simulada a 2,4 GHz en FR4 (06-12), solo con la malla de 0,2–0,3 mm: con 0,4 mm baja a −9 dB y la frecuencia cae un 2,5 %. Los valores por defecto (2 directores, '
                  'carga de −65 Ω ≈ 1 pF) son los del mejor punto; en otras bandas hay que centrar largo y carga simulando. Con la carga en 0 son tiras continuas, con menos ganancia y banda. '
                  'La carga admite ±10 Ω. Con 3 o 4 directores la ganancia casi no sube (5,4–5,5 dBi). A 868 MHz funciona (largo 141 mm, −24 dB, 5,2–5,4 dBi); '
                  'a 5,8 GHz adapta (−18 dB, 4,2 dBi) pero el haz sale hacia atrás y abajo.'),
    ],
    'huygens_planar': [
        ('aviso', 'Simulado a 2,4 GHz en FR4 (07-12) solo con el bucle parásito y la carga inductiva por defecto (+150 Ω): −16,9 dB en el centro, 4,0 dBi, η 91 %, haz hacia +y (hacia el bucle). Con más carga (220 Ω) '
                  'la ganancia sube a 4,4 dBi y la adaptación baja a −12 dB; con X ≥ 150 Ω la FDTD con elementos concentrados es poco fiable. La opción «conectado» (Egyptian axe) no funciona (R de entrada de ~7 Ω).'),
    ],
    'bucles_superdirectivos': [
        ('aviso', 'No funciona: en simulación la resistencia de entrada sale de 2–9 Ω y no adapta ni con redes en L razonables. Se deja por si alguien lo prueba con otro sustrato. '
                  'El bucle excitado resuena con la capacidad del solape entre caras, que depende del grosor y la εr reales.'),
    ],
    'array_superdirectivo': [
        ('aviso', 'Válido solo con reflector (haz perpendicular a la placa). Los valores por defecto son 4 dipolos en PTFE ZYF265D de 1,52 mm a 2,4 GHz: −20,6 dB en el centro (−11 dB en el borde de la ISM), 11,7 dBi, η 97 %, haz a ~20° del cénit; '
                  'depende de la malla (otro paso da −13 a −22 dB y la resonancia se mueve entre 2390 y 2600 MHz). En FR4 la eficiencia baja al 61 % (8 dBi); con 2 dipolos y reflector en PTFE da 9,1–9,7 dBi (η 99 %).'),
        ('aviso', 'En el plano (sin reflector, haz hacia +y) no funciona: el camino de la rama 2 ya da 468° y la fase real no sigue a `desfase`. Con 2 columnas el S11 queda en −8 dB. '
                  'Las ramas en paralelo dan 50 Ω solo si cada dipolo presenta ~100 Ω.'),
    ],
    'dipolo_plegado': [
        ('aviso', 'Simulado a 2,4 GHz en FR4, sin medir. El transformador λ/4 es teórico: en otra banda hay que centrar simulando. El lazo queda en cortocircuito '
                  'en continua (vivo a masa por la vía) y se exporta con todo el cobre a masa, como la Yagi de dipolo plegado.'),
    ],
    'moxon': [
        ('aviso', 'Sin medir. Las cotas por defecto salen de un Moxon de hilo en el aire (ancho 0,477 λ, colas y hueco como fracción del ancho) y no están calibradas para el FR4: '
                  'a 2,4 GHz dan −3,6 dB. Con la alimentación por detrás el reflector queda unido a la tira de masa donde lo cruza la línea y el haz sale hacia +y; con la frontal '
                  '(`alimentacion` = 1) el reflector queda aislado y el haz sale hacia el conector.'),
        ('aviso', 'Diseño optimizado en simulación a 2,4 GHz sobre FR4 de 1,6 mm (1-12): alimentación frontal, ancho 38,6 mm, cola del excitado 1,8 mm, hueco 12,3 mm, cola del '
                  'reflector 3,5 mm, pista 3,9 mm (excitado 3,5, reflector 2,8), tira de masa 7,8 mm, colas inclinadas 15,9°, transformador de 51,7 Ω y línea de alimentación de 34,2 mm: '
                  '−16,9 dB, 5,6 dBi, F/B 19 dB, placa de unos 47 × 56 mm. Un director aislado delante del excitado no mejora el resultado.'),
    ],
    'lpda': [
        ('aviso', 'Simulada a 2,4 GHz, sin medir. El haz sale hacia los dipolos pequeños, o sea hacia el conector: el cable queda delante de la antena. '
                  'La línea de dos caras es una microstrip de 50 Ω, no la línea de impedancia más alta que usan las log-periódicas de hilo.'),
    ],
    'antena_ranura': [
        ('aviso', 'Simulada a 2,4 GHz, sin medir. El mejor punto simulado en FR4 (ranura de 79,8 × 3,7 mm, stub de 12,7 mm y desplazamiento de 2,3 mm) no son los valores por defecto: '
                  'hay que centrar simulando. Radia por las dos caras y necesita una masa de ~2 largos de ranura.'),
    ],
    'espiral': [
        ('aviso', 'Sin medir. Se alimenta con un coaxial soldado por detrás, en el centro (sin balun): el cable altera la cara trasera y no está en la simulación.'),
        ('info', 'Con el radio de 27,7 mm la simulación da polarización circular (razón axial 0,9 dB, RHCP hacia +z y LHCP hacia −z, η 86 %, 3,1 dBi) pero '
                 'la espiral queda reactiva (40 − j52 Ω a 2,44 GHz): una bobina de 3,3–3,6 nH en serie con el coaxial la deja en −19,8 dB en toda la banda '
                 '(aplicada por circuito, no en la FDTD). Con el radio pequeño (14,6 mm) no es circular.'),
    ],
    'torniquete': [
        ('aviso', 'Simulado a 2,4 GHz, sin medir. El desfase de 90° debería salir de la diferencia de largo entre los dos dipolos, pero la razón axial se queda en 9–13 dB: '
                  'úsalo como antena lineal, no para GPS. Se alimenta con un coaxial soldado por detrás, en el centro.'),
    ],
    'monopolo_uwb': [
        ('aviso', 'Sin medir. El tamaño sale de la fórmula del disco de Ray (f baja ≈ 72 GHz·mm / altura total), sin calibrar para el FR4. En banda ancha (24-11) da S11 ≤ −8,6 dB de 2,4 a 8 GHz, sin llegar a −10 dB en 5–8 GHz; el hueco entre la masa y el radiador es lo que más ajusta la adaptación en toda la banda.'),
    ],
    'uwb_cpw': [
        ('aviso', 'Sin simular ni medir. El simulador solo tiene puerto de microstrip (con masa debajo): hay que añadir uno coplanar. El hueco de la línea de 50 Ω '
                  'se calcula con la fórmula de la CPW sin plano trasero; con tiras estrechas sale por debajo de lo que fabrica JLC.'),
    ],
    'parche_cp': [
        ('aviso', 'No adapta (simulado a 2,4 GHz y en GNSS L1): centrado en GNSS L1 queda en −5,4 dB con Z ≈ 20 Ω, η 26 % y razón axial de 10 dB. El desfase de 90° es un meandro de λg/4 en una de las dos ramas: solo es exacto en una frecuencia, así que la razón axial buena sería estrecha aunque adaptara.'),
    ],
    'array_serie': [
        ('aviso', 'No vale en FR4: simulado a 2,4 GHz adapta (−15,8 dB) pero la eficiencia es del 32 %: el FR4 (tanδ 0,02) se come dos tercios de la potencia en la línea y los parches. '
                  'En PTFE ZYF265D de 1,65 mm la eficiencia sube al 90 % (9,8 dBi), con la adaptación justa (−10,5 dB) y sin comprobar con otra malla.'),
        ('aviso', 'Sin medir. Los parches comparten la corriente de la línea: la adaptación de entrada y el reparto de amplitud no están calculados, '
                  'solo la separación λg para la fase. Con muchos parches el último recibe poca potencia.'),
    ],
    'antena_siw': [
        ('aviso', 'No vale en FR4: simulada a 2,4 GHz adapta pero con η 12 % (en la réplica del artículo a 5 GHz, η 6–9 %). En PTFE la eficiencia sube al 78 % (7,7 dBi), '
                  'pero no adapta (−2,1 dB como mejor de 19 puntos).'),
        ('aviso', 'Sin medir. Lleva ~200 vías (hilos PEC en la simulación) y la guía se cierra en cortocircuito en continua (vivo y masa unidos por las vías). '
                  'El largo y el desplazamiento de las ranuras no están calibrados.'),
    ],
    'bobina_nfc': [
        ('aviso', 'Se calcula, no se simula (campo cercano a 13,56 MHz). La capacidad parásita y el efecto de proximidad (Q) son estimaciones sin calibrar: mide L con el NanoVNA '
                  'a baja frecuencia y ajusta el condensador. A 125–134 kHz una bobina impresa no llega a los mH necesarios: hace falta ferrita.'),
    ],
    'etiqueta_uhf': [
        ('aviso', 'Sin simular ni medir. La impedancia del chip por defecto (R 11 Ω, C 1,3 pF, umbral −18 dBm) es típica: cámbiala por la de su hoja de datos. '
                  'La antena debe ser el conjugado del chip, no de 50 Ω; con metal o agua cerca se desadapta.'),
    ],
    'array_fase': [
        ('aviso', 'Simulado a 2,4 GHz en FR4 y PTFE, sin medir: el retardo de una rama no inclina el haz y desadapta la antena. El acoplo entre los dos dipolos mueve la frecuencia: hay que centrar simulando.'),
    ],
    'diedro': [
        ('aviso', 'Tres placas que se sueldan en las bisagras y se sujetan con una escuadra: pocas simulaciones y sin medir. La unión soldada no está modelada '
                  '(la simulación la toma como cobre continuo).'),
    ],
    'reflector_esquina': [
        ('aviso', 'Tres placas (el dipolo y dos reflectores) que se montan a mano con una escuadra: una sola simulación y sin medir. Las placas reflectoras se '
                  'simulan como láminas de cobre; el vértice va truncado para dejar pasar la línea de alimentación.'),
    ],
    'yagi_bibanda': [
        ('aviso', 'No funciona en la banda baja (simulada el 24-11): con los dos dipolos en la misma línea, el tramo que sigue hasta el dipolo de 5,8 GHz hace de stub en paralelo sobre el de 2,4 GHz, que se queda en −1,7 dB (9 variantes de largo, ±3 %). La banda alta sí adapta (−10,5 a −20,5 dB). Falta otra topología: el dipolo alto antes que el bajo, o una trampa en la línea.'),
    ],
    'yagi_cruz': [
        ('aviso', 'Dos placas (una con ranura, la otra entra por ella) y dos conectores: sin simular ni medir. La ranura parte por la mitad los directores '
                  'de la placa horizontal. Para polarización circular hace falta ~90° entre las dos placas (retardo espacial o cables de distinta longitud).'),
    ],
    'helice_normal': [
        ('aviso', 'Hélice de flex enrollada: simulada sin centrar (no adapta) y sin medir. El flex se simula como un hilo en el aire (sin su dieléctrico) y el largo de hilo '
                  'para resonar sale de una fórmula sin calibrar.'),
    ],
    'helice_cuadrifilar': [
        ('aviso', 'No se simula desde la interfaz (la alimentación en cuadratura es de dos puertos): herramientas/helice_flex.py la simula y '
                  'herramientas/red_cuadrifilar.py calcula el híbrido de 90° y la red en L de cada dipolo (D 32 mm, ¼ de vuelta: razón axial 0 dB en el cénit, '
                  '≈ 3 dBi RHCP, eficiencia de adaptación 0,96). Híbrido ideal, flex sin su dieléctrico y sin medir.'),
    ],
    'monopolo_koch': [
        ('info', 'Fabricado (con marcas y puentes) y medido a 2,4 GHz (28-11): con los puentes abiertos, S11 ≤ −10 dB de 2317 a más de 2700 MHz. Cerrar un puente baja la frecuencia '
                 'un 2–3 %, menos de la mitad de lo que calcula el programa (6,3 %): mide después de cada uno.'),
    ],
    'monopolo_recto': [
        ('info', 'Con el conector IPEX a 2,4 GHz la masa automática da −6,9 dB; con la masa manual (largo 25 mm, ancho 40 mm) '
                 'adapta (−14,6 dB, η 95 %).'),
        ('info', 'Con una placa en vez de una pista (monopolo de placa, sin masa bajo la placa) también adapta a 2,4 GHz: 3 mm de ancho '
                 '−12,9 dB (η 99 %), 6 mm −10,0 dB con 260 MHz de banda; no mejora a la pista fina.'),
    ],
    'dipolo': [
        ('info', 'El dipolo recto con coaxial, fabricado y medido a 2,4 GHz (28-11): mínimo de −33 dB en 2542 MHz (+3,2 % sobre lo simulado) y S11 ≤ −10 dB de 2224 a 2671 MHz.'),
        ('aviso', 'Con brazos anchos de tipo parche no funciona: de 4 a 12 veces el ancho de pista da de −6,7 a −1,6 dB a 2,4 GHz y '
                  'de −5,8 a −2,2 dB a 5,8 GHz aun recentrando el largo. Para más banda usa el bowtie.'),
    ],
    'monopolo_meandro': [
        ('aviso', 'La frecuencia salta varios % con pequeños cambios del alto (ruido de malla con el meandro): '
                  'el ajuste puede necesitar más iteraciones. Con masa pequeña puede no llegar a −10 dB.'),
    ],
    'monopolo_flecha': [
        ('aviso', 'Simulada a 2,4 GHz: con la iteración 1 y la pista de 0,79 mm adapta (−15,9 dB, η 93 %, 2,2 dBi); las iteraciones 2 y 3 '
                  'no (−3 a −7 dB). No se conoce ninguna antena publicada con esta curva. El tamaño y la longitud equivalente son una '
                  'estimación sin calibrar. Sin medir.'),
    ],
    'monopolo_hilbert': [
        ('grave', 'Resuena, pero sin red en π adapta muy mal (−2,7 dB a 2,4 GHz y −4,6 dB a 868 MHz en simulación). '
                  'Usar la versión ajustable con red en π. A 868 MHz cada simulación tarda más de 3 h. Con orden 2 y pista de 0,2 mm el mejor es −1,4 dB a 2,4 GHz.'),
    ],
    'monopolo_sierpinski': [
        ('info', 'Fabricado y medido a 2,4 GHz (22-11): mínimo de −34 dB en 2502 MHz (+1,0 % sobre lo simulado) y S11 ≤ −10 dB de 2269 a más de 2700 MHz. '
                 'La ganancia y la eficiencia no se han medido.'),
        ('info', 'Banda muy ancha: durante el ajuste el centro de banda puede saltar entre dos resonancias.'),
    ],
    'parche_rectangular': [
        ('info', 'Fabricado y medido a 2,4 GHz (28-11): mínimo de −12 dB en 2419 MHz (−0,8 % sobre lo simulado) y 21 MHz de banda, la mitad de la simulada.'),
        ('aviso', 'Banda estrecha en FR4 de 1,6 mm (~36 MHz a 2,4 GHz): no cubre toda la ISM de 83,5 MHz. '
                  'Eficiencia ~47 % por las pérdidas del FR4. A 5,8 GHz con alimentación por ranura (alimentacion = 1, ranura estimada) '
                  'adapta en toda la banda (−10,6 dB, η 60 %, 4,7 dBi); a 1,2 GHz no.'),
    ],
    'ifa': [
        ('info', 'Simulada a 868 MHz, 1,2 GHz, 2,4 y 5,8 GHz (−11 a −17 dB; −14 dB a 1,2 GHz con la altura y la toma ajustadas) con la toma y la altura centradas por simulación. '
                 'La toma fija la impedancia: afínala simulando. Sin medir.'),
        ('info', 'Con «Bandas» = dos bandas lleva una segunda rama corta para la banda alta (868 MHz y 2,4 GHz). Experimental: '
                 'en simulación el resultado depende mucho de la malla (de −11 dB en las dos bandas a −4 dB en la alta).'),
    ],
    'pifa': [
        ('info', 'Simulada a 868 MHz, 1,2 GHz (−13,7 dB), 2,4 y 5,8 GHz (−12 a −22 dB, con más banda que la IFA fina) con la toma, la altura y '
                 'el ancho del brazo centrados por simulación. Sin medir.'),
    ],
    'dipolo_sleeve': [
        ('aviso', 'Simulada de 868 MHz a 5,8 GHz (−13 a −18 dB), sin medir. Con el conector SMA, la manga de masa es el '
                  'segundo brazo; el cable puede radiar si la manga es corta (usa una ferrita al medir).'),
    ],
    'vivaldi': [
        ('aviso', 'Simulada a 2,4 GHz con dos perfiles, sin medir: banda ancha (boca 90 mm: −28,8 dB, banda 1,5–2,8 GHz, 3,9 dBi, η 89 %) y alta ganancia '
                  '(boca 130 mm: −12,9 dB, banda 2,2–2,6 GHz, 6,1 dBi, η 88 %; adaptación justa, sensible a la malla). Aletas de más de 90 mm bajan la ganancia por la '
                  'pérdida del FR4. En otras bandas los perfiles se escalan con λ sin simular; a 5,8 GHz solo está simulado el diseño antiguo (−12,3 dB con aleta de 69 mm y tasa 4). '
                  'A 868 MHz la placa sale muy grande y no se ha simulado. La transición de la línea a las aletas puede necesitar ajuste.'),
    ],
    'colineal_dipolos': [
        ('aviso', 'Simulada a 2,4 GHz (−12,7 dB, banda 2357–2520 MHz, 4,1 dBi, η 59 %) con el factor de línea por defecto (1,0: '
                  'acortar las líneas un 10 % empeora, −8,4 dB); a 5,8 GHz −13,8 dB con 4 elementos, factor de línea 1,1 y ancho de brazo ×1,05 (η 50 %, 3,5 dBi; con el factor 1,0, −7,7 dB). Las pérdidas del FR4 en los tramos de '
                  'microstrip (~0,05 dB/cm a 2,4 GHz) se comen parte de la ganancia: con RO4350B sube a 7 dBi, pero deja de adaptar. '
                  'La placa es larga. El cable coaxial real, pegado a la placa, no está modelado: en la simulación la alimentación '
                  'es la línea desde el borde.'),
        ('aviso', 'Construcción modular (módulos iguales unidos por el canto): la cadena simulada de 4 módulos en FR4 da −12,9 dB (banda 2342–2541 MHz), 4,0 dBi y η 61 % a 2,4 GHz. '
                  'Más módulos no suben la ganancia en FR4 (6: 4,0 dBi, η 48 %; 8: 5,3 dBi, η 38 %); con RO4350B sí (4: 6,0 dBi; 8: 8,9 dBi, η > 90 %, sin centrar). '
                  'Solo está centrada a 2,4 GHz; a 868 MHz, sin centrar, da 3,9 dBi (η 69 %) pero resuena a 1034 MHz: hay que centrarla simulando (la placa entera mide 84 cm). La unión soldada entre placas NO está simulada ni medida.'),
        ('aviso', 'EXPERIMENTAL · «U de Koch (patas fractales)»: las patas de la U son curvas de Koch. En una placa, 4 dipolos a 2,4 GHz en FR4, la iteración 1 acorta la placa un 9–18 % '
                  '(301 → 248–275 mm) pero la ensancha de 20 a ~36 mm y adapta peor que la U recta (−8 a −11 dB frente a −12 dB; 4,1–5,7 dBi frente a 4,0 dBi). '
                  'Con patas de 2,5 mm las iteraciones 2 y 3 se funden en un bloque macizo; en módulos no funciona (−1,4 dB). Es una curiosidad: no la recomendamos para una placa real.'),
        ('aviso', 'Línea plegada entre dipolos (linea_plegada = 1, simulada a 2,4 GHz en FR4, 4 dipolos, centrada): un bucle en «C» en el tramo libre acerca los dipolos de 78 a 55 mm. La U recta pasa de 301 a 216 mm (−28 %), de −12,1 a −19,7 dB de S11 y de 4,05 a 4,8 dBi (η 58 → 76 %); con U de Koch 194 mm (−35 %), −20,6 dB y 4,3 dBi. '
                  'El diagrama también mejora: con menos de media longitud de onda entre dipolos (0,45 λ0) desaparecen los lóbulos de rejilla (6–8 lóbulos con 0,64 λ0) y queda un anillo alrededor del eje largo, con nulos a lo largo de él. Solo en una placa y en serie; sin medir.'),
    ],
    'parche_ranura': [
        ('aviso', 'No adapta a 2,4 GHz en FR4 (−4,1 dB como mejor de 66 puntos, η 29 %) ni en PTFE (−1,5 dB, η 83 %). El tamaño y la posición de la ranura en U no están calibrados '
                  'y desplazan la frecuencia. Sin medir.'),
    ],
    'parche_apilado': [
        ('aviso', 'A 2,4 GHz no adapta en FR4 (−2,8 dB como mejor); en PTFE ZYF265D de 1,52 mm adapta solo de 2425 a 2465 MHz (7,3 dBi, η 91 %). '
                  'Es un parásito acoplado en la misma cara, no un apilado de verdad (que necesitaría una segunda placa).'),
    ],
    'parche_circular': [
        ('grave', 'Simulado en GPS L1, 2,4 y 5,8 GHz: no llega a −10 dB en la banda (mejor −4,4 dB en RO4350B en GPS L1 y −5,9 dB '
                  'a 2,4 GHz) y la razón axial no baja de 6 dB (hace falta < 3 dB para polarización circular). Con FR4 la eficiencia '
                  'es del 4 al 44 %. La diagonal elige el sentido de giro (0: derecho, 1: izquierdo). La alimentación por el borde no '
                  'da polarización circular en estas pruebas: no usarlo para GPS.'),
    ],
    'parche_minkowski': [
        ('aviso', 'Eficiencia baja en FR4 (~33 % en la iteración 1, ganancia ~1 dBi) y banda estrecha (~36–41 MHz). En RO4350B η 76 % y '
                  '5,2 dBi, pero la banda es de solo ~19 MHz. A 5,8 GHz −8,5 dB.'),
    ],
    'jpole': [
        ('aviso', 'J-pole recta: con el hueco entre brazos ampliado y la toma al 26 % del adaptador (los valores por defecto desde la 0.3.0) '
                  'adapta a 868 MHz (−15 dB), 915 MHz (−10 dB), 1,2 GHz (−9,7 dB), GPS L1 (−11,8 dB) y 2,4 GHz (−12 dB; con otras mallas, −6 a −9 dB), con η del 86 al 92 %; '
                  'simulada sin centrar y sin medir. A 5,8 GHz no adapta (la parte real se queda en ~20 Ω). Si cambias el hueco o la toma, '
                  'vuelve a simular: el largo del radiador está calibrado para esos valores.'),
        ('info', 'Con «Bandas» = dos bandas son dos J-pole unidas por un puente en la cara inferior (868 MHz y 2,4 GHz). Experimental: '
                 'en simulación el resultado depende mucho de la malla (de −11 dB en las dos bandas a −3 dB en la alta). Con radiadores '
                 'de Koch no funciona (−5 dB como mucho).'),
        ('aviso', 'Sin plano de masa, el coaxial de la medida forma parte de la antena: la simulación con 8–13 cm de cable pegado al brazo empeora '
                  'unos 4 dB y mueve el mínimo ~100 MHz. Mide con el cable lo más corto posible y un choke o ferrita pegada a la toma, y no '
                  'toques la antena ni el cable.'),
    ],
    'jpole_koch': [
        ('grave', 'Fabricada y medida a 2,4 GHz (28-11, con un coaxial de 8 cm): no adapta (−0,3 a −1,5 dB en la banda ISM), aunque su modo principal (~1,75 GHz) sí coincide con la simulación. '
                  'En simulación ese diseño es marginal (−9 a −11 dB según la malla) y empeora unos 4 dB con un cable de 8–13 cm: al no tener masa, el cable influye. '
                  'Mide con un choque junto a la toma. Las versiones optimizadas (docs/desarrollo/placas_pedidas_2G4.md) solo están simuladas.'),
        ('info', 'Simulada a 868 MHz (−17,5 a −19,8 dB) y 1,2 GHz (−10,6 dB con la toma 0,37 y el adaptador ×1,13), con una eficiencia del 89 al 94 %; a 5,8 GHz no adapta (−3 dB). '
                 'A 868 MHz el Koch no acorta el radiador: sale más grande que el recto.'),
    ],
    'bucle': [
        ('aviso', 'La resistencia de entrada del anillo es de 3–15 Ω (la de radiación, ~1,5 Ω): sin la red en π la S11 sale casi 0 dB. '
                  'La red en π (Z1, Z2 y Z3) viene activada: «Ajustar a la frecuencia simulando» calcula con la Z simulada una red en L con valores E24 '
                  'y la muestra (se monta en Z1 y en Z2 o Z3); con una medida, el asistente da los valores reales.'),
        ('info', 'Simulado con FR4 de 1,6 mm; la red en L se aplica por circuito sobre la Z simulada del anillo: a 868 MHz (anillo de 25 mm, 0,26 pF; 0,56 nH en serie y '
                 '12 pF a masa) adapta a −33 dB con 9 MHz de banda, η 43 % y −1,7 dBi; a 2,4 GHz (10,7 mm, sin condensador; 2,4 pF en serie y 2 pF a masa), −30 dB con '
                 '44 MHz, η 50 % y −1,6 dBi. Más de la mitad de la potencia se pierde en el cobre y en el condensador (Q de 250): sube la Q y el ancho de la pista.'),
        ('info', 'Anillo redondo (diámetro = lado): calibrado de 750 a 1224 MHz (±3 %); con menos de 16 mm no se deja generar (la alimentación no encaja en el círculo; '
                 'a 2,4 GHz no cabe): usa el cuadrado. La FDTD con la red como componentes concentrados no es fiable con C ≥ 2 pF, por eso se calcula por circuito.'),
        ('info', 'A 2,4 GHz el anillo no lleva condensador (menos de 0,1 pF no existe): se afina con el lado y el hueco queda abierto. '
                 'La frecuencia depende mucho del lado, de la masa y de lo que haya cerca: simula y mide. «Ajustar tamaño» da el lado '
                 'con la fórmula (±5 %).'),
    ],
    'yagi_koch': [
        ('grave', 'Con elementos de Koch radia hacia atrás (hacia el reflector) y adapta mal (−3,5 dB) en simulación: no fabricarla.'),
        ('aviso', 'Con dipolos rectos (iteración 0) y 3 directores, optimizada a 2,4 GHz, radia hacia delante: −9,7 dB y 6,8 dBi en FR4, −11,5 dB y 7,7 dBi en PTFE. Está simulada con una sola malla '
                  'y un óptimo anterior no aguantó el cambio de malla: verifícala antes de fabricarla.'),
    ],
    'yagi_boom': [
        ('aviso', 'Fabricada y medida a 2,4 GHz (22-11, recta de 2 directores): mínimo de −12 dB en 2534 MHz (+3,6 % sobre lo simulado) y banda de 2481 a 2582 MHz, más estrecha que la simulada: '
                  'en la parte baja de la ISM se queda en −8 dB. Falta repetirla con ferrita en el cable y medir el haz.'),
        ('aviso', 'Con alimentación directa, la Yagi solo adapta alejando el reflector (~0,39 λ0), lo que alarga la '
                  'placa. La versión probada: elementos rectos, 2 directores, 7,2 dBi (2,4 GHz y 868 MHz); a 5,8 GHz adapta con el haz '
                  'hacia delante (−16,4 dB, 5,9 dBi, η 74 %, con el reflector ×1,15).'),
        ('info', 'Con recortes de aligerado (aligerado = 1): a 868 MHz y a 5,8 GHz casi no cambia (−8,6 dB y −12,0 dB, η 87 % y 72 %; '
                 'la frecuencia sube un 6–8 %), pero a 2,4 GHz con el margen por defecto la adaptación cae a −2,3 dB y el haz se invierte; '
                 'con el margen a 6 mm da −6,0 dB, η 75 %, con el haz hacia delante. Simula siempre una Yagi aligerada antes de fabricarla.'),
    ],
    'array_parches': [
        ('aviso', 'Sin terminar de validar: el centro de la banda salta mucho con cambios pequeños y cada iteración '
                  'tarda horas (17 M celdas en el 2×2); con el tamaño por defecto resuena un 16 % por debajo y la '
                  'eficiencia es ~22 %. A 5,8 GHz, agrandado ×1,2, llega a −7,7 dB pero con η 12 %.'),
    ],
    'panel_dipolos': [
        ('info', 'El ajuste no itera la frecuencia (el S11 de la red corporativa es ondulado): el tamaño inicial está '
                 'calibrado con simulaciones 2×2 a 2,4 GHz y a 5,8 GHz (brazo de 6,6 mm: −10,5 dB en toda la banda, pero el S11 '
                 'cambia mucho con el largo y con la malla: un +15 % de paso lo deja en −4,7 dB); a 868 MHz no se ha '
                 'simulado (placa de 383 × 283 mm) y en el 4×4, simúlala. Con la malla fina el '
                 'haz sale casi de frente (0–3°): la inclinación de 9° de antes era un artefacto de la malla. En el 2×2 de '
                 'Sierpinski las iteraciones 1, 2 y 3 dan lo mismo (≈12,6 dBi, mismo largo de brazo). A 2,4 GHz −10,1 dB con el reflector '
                 'a 0,125–0,163 λ y el brazo ×1,04; a 5,8 GHz −9,8 dB con el reflector a 0,175 λ y el brazo ×0,82. Con recortes de aligerado a 2,4 GHz, −7,8 dB '
                 '(la frecuencia sube un 3 %).'),
    ],
    'colineal_coco': [
        ('aviso', 'Radia (D 4,7 dBi) pero las pérdidas del FR4 dejan la eficiencia en ~53 % y la ganancia en ~1,9 dBi: '
                  'no se nota la ganancia de colineal. A 868 MHz sale peor (η 26 %, −2 dBi, S11 −7,8 dB): no la uses ahí. Con 2 a 6 secciones, otro ancho exterior y otro hueco, a 2,4 GHz el mejor da −4,1 dB y η 24–35 %.'),
    ],
    'colineal_franklin': [
        ('aviso', 'Adapta (−19 dB a 2,4 GHz, −35 dB a 868 MHz) pero con poca banda (62 y 23 MHz) y solo 2,2–2,8 dBi: '
                  'no se nota la ganancia de colineal. Experimental.'),
    ],
}


def problemas(clave, p=None, f_MHz=None):
    p = p or {}
    out = list(FIJOS.get(clave, []))
    it = int(p.get('iteracion', 0) or 0)
    if clave == 'yagi_boom':
        if it > 0:
            out.append(('aviso', tr('Con elementos de Koch: la iteración 1 adapta (−21 dB) pero radia hacia atrás; la iteración 2 '
                                 'a 2,4 GHz sí funciona con el haz hacia delante (−14,4 dB, η 81 %, con el reflector ×1,35 y '
                                 'el director ×0,76), pero con solo 2,6 dBi. Los elementos rectos dan más ganancia (iteración 0).')))
        alim = int(p.get('alimentacion', 0) or 0)
        if alim == 1:
            out.append(('aviso', tr('Con transformador λ/4: radia hacia delante, pero banda estrecha (~50 MHz) y '
                                 'eficiencia ~55 %.')))
        elif alim == 2:
            out.append(('grave', tr('Con dipolo plegado ha salido radiando hacia atrás (F/B −3,6 dB) y con menos '
                                 'ganancia (5,6 dBi). Usar alimentación directa.')))
        if int(p.get('unir_boom', 0) or 0) == 1:
            out.append(('aviso', tr('Con los directores unidos al boom la frecuencia salta entre modos durante el '
                                 'ajuste y adapta algo peor que con directores sueltos.')))
    if clave == 'parche_minkowski' and it >= 2:
        out.append(('grave', tr('Iteración {0}: eficiencia ~30 % y ganancia < 1 dBi en simulación (adapta, pero casi no radia); la estimación del tamaño falla 10–40 %. Usar la iteración 1.', it)))
    if clave == 'array_parches' and int(p.get('elemento', 0) or 0) == 1 and it >= 3:
        out.append(('aviso', tr('Minkowski de iteración 3 en el array: los cuellos pueden quedar por debajo de las '
                             'reglas de fabricación.')))
    if clave == 'panel_dipolos' and int(p.get('simetrico', 0) or 0) == 1:
        out.append(('aviso', tr('La disposición simétrica con cruce no corrige la inclinación del haz y empeora la '
                             'adaptación (−10 dB frente a −15,7 dB de la normal). Mejor «Todos iguales».')))
    if clave == 'dipolo' and it > 1:
        out.append(('info', tr('Dipolo de Koch: solo está simulada la iteración 1 (el recto, también).')))
    if clave == 'dipolo_bowtie':
        out.append(('info', tr('Bowtie y bowtie de Sierpinski (iteración 2): simulados a 2,4 GHz y 868 MHz, con más '
                               'banda que el dipolo recto; otras iteraciones de Sierpinski, sin calibrar.')))
    if clave == 'panel_dipolos' and int(p.get('tamano', 2) or 2) == 1:
        out.append(('aviso', tr('Panel de un solo elemento: el S11 salta mucho con el largo del brazo y con el '
                               'reflector (resuena lejos del objetivo con el tamaño por defecto). Simúlala y '
                               'ajústala antes de fabricar.')))
    if clave == 'panel_dipolos' and int(p.get('elemento', 0) or 0) == 1 and int(p.get('tamano', 2) or 2) >= 2:
        out.append(('info', tr('Panel con bowtie liso: en simulación adapta de forma más irregular que con dipolos '
                               'rectos o bowtie de Sierpinski (2,4 GHz).')))
    if int(p.get('conector', 0) or 0) == 1 and clave.startswith('monopolo'):
        out.append(('aviso', tr('Con IPEX el monopolo recto adaptó mal en simulación (−7 dB): la transición del pad '
                             'central está en revisión. Con SMA va bien.')))
    if int(p.get('aligerado', 0) or 0) == 1:
        if clave == 'yagi_boom':
            out.append(('aviso', tr('Yagi aligerada: a 2,4 GHz, con el margen por defecto, deja de adaptar (−2,3 dB) y el haz se invierte; '
                                    'con el margen a 6 mm da −6,0 dB. A 868 MHz y 5,8 GHz casi no cambia. Simúlala antes de fabricar.')))
        elif clave == 'panel_dipolos':
            out.append(('aviso', tr('Panel aligerado simulado a 2,4 GHz: la adaptación baja de −10,1 a −7,8 dB y la frecuencia '
                                    'sube un 3 %. Simúlalo antes de fabricar.')))
        else:
            out.append(('info', tr('Los recortes de aligerado no se han simulado todavía: quitar FR4 sube algo la '
                                   'frecuencia. Simúlala antes de fabricar.')))
    if clave in ('jpole', 'ifa', 'monopolo_sierpinski') and int(p.get('multibanda', 0) or 0) == 1 and f_MHz and f_MHz > 1000:
        out.append(('grave', tr('Dos bandas: la banda de uso es la BAJA (868 o 915 MHz); la alta sale sola a ~2,4 GHz. '
                                'Elige 868 o 915 MHz arriba.')))
    if clave in ('jpole', 'ifa') and int(p.get('multibanda', 0) or 0) == 1:
        out.append(('aviso', tr('Dos bandas, experimental: con una malla de 1 mm la simulación da −10 a −12 dB en 868 MHz y 2,4 GHz, pero con '
                                'otra malla la banda alta se cae (−3 a −7 dB): el resultado es frágil y una diferencia de pocos milímetros al fabricar puede '
                                'sacarla de −10 dB. Probadas 18 variantes de las medidas de la segunda rama con tres pasos de malla: ninguna da −8 dB '
                                'en las dos bandas con todos. Solo probada con la banda baja en 868 MHz. Simúlala (con la verificación de malla) y mídela antes de fiarte. '
                                'No se ajusta como las de una banda: la simulación mide las dos a la vez.')))
    if clave == 'monopolo_sierpinski' and int(p.get('multibanda', 0) or 0) == 1:
        out.append(('info', tr('Dos bandas: simulado con la banda baja en 868–870, 902–928 o 863–928 MHz y la alta en 2400–2483,5 MHz '
                               '(S11 de −10 a −13 dB en las dos, ~2 dBi abajo y ~4,5 dBi arriba); para otras bandas, simúlalo. '
                               'Placa grande (~96 × 115 mm).')))
    if f_MHz and f_MHz > 4000:
        if clave in SIMULADOS_58:
            out.append(('aviso', tr('5,8 GHz: este tipo adapta en simulación una vez centrado, pero no hay ninguna placa medida a esta frecuencia '
                                    'y las pistas y huecos son muy pequeños. Simula y mide antes de fabricar.')))
        else:
            out.append(('aviso', tr('5,8 GHz: sin validar. Las estimaciones de tamaño no están calibradas a esta '
                                    'frecuencia y las pistas y huecos son muy pequeños. Simula y mide antes de fabricar.')))
        if clave in ('monopolo_hilbert', 'yagi_koch'):
            out.append(('grave', tr('A 5,8 GHz este tipo no se puede fabricar: la pista queda por debajo de lo que JLC '
                                    'admite o las piezas chocan en el DRC de KiCad. Usa otro tipo.')))
        out.append(('aviso', tr('Pérdidas a 5,8 GHz: el FR4 de JLC (tanδ 0,02) pierde del orden de 0,1 dB por cm de línea y '
                                'la eficiencia de la antena baja bastante; en arrays y paneles, la red de alimentación '
                                'puede sumar varios dB. Con RO4350B las pérdidas son mucho menores.')))
    elif f_MHz and 800 < f_MHz < 2600 and abs(f_MHz - 866.5)/866.5 > 0.02 and abs(f_MHz - 2441.75)/2441.75 > 0.02:
        out.append(('info', tr('Entre las frecuencias simuladas (868 MHz y 2,4 GHz): el tamaño se interpola y no se ha '
                               'simulado a esta frecuencia. Simúlala antes de fabricar.')))
        if 1500 < f_MHz < 1700:
            out.append(('aviso', tr('GPS e Iridium emiten con polarización circular y esta antena es lineal: pierdes '
                                    '~3 dB. Para recibir con buena sensibilidad hace falta un parche de polarización circular.')))
    elif f_MHz and abs(f_MHz - 2441.75)/2441.75 > 0.2 and clave not in VALIDADOS_868:
        out.append(('info', tr('Este tipo solo se ha validado en simulación a 2,4 GHz: a otras frecuencias la estimación '
                            'puede fallar más. Simúlala.')))
    return out


AVISO_GENERAL = ('Casi todo está validado solo en simulación, con εr 4,5 para el FR4 de JLC. De las seis antenas de 2,4 GHz fabricadas y medidas, tres adaptan en toda la banda '
                 '(Sierpinski, Koch y dipolo), dos solo en parte (Yagi y parche) y una no adapta (J-pole de Koch); la frecuencia real sale entre un 1 % por debajo y un 6 % por encima de la simulada. '
                 'Mide siempre antes de dar una antena por buena.')
