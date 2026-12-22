# Estado real de Chirptenna

*Archivo generado por `herramientas/estado_real.py` a partir de `antenas/problemas.ESTADO`; no se edita a mano.*

## Qué está medido

- Seis antenas de 2,4 GHz y dos cupones de εr, fabricados en JLCPCB (FR4 de 1,6 mm) y medidos con el NanoVNA el 22-11 y el 28-11. Tres antenas adaptan en toda la banda ISM, dos solo en parte y una no adapta.
- Solo se ha medido la adaptación (S11). **La ganancia, la eficiencia y el diagrama son siempre de simulación.**
- No se ha fabricado ninguna placa del generador a 868 MHz, a 5,8 GHz ni en PTFE.
- εr del FR4: sin cerrar. Los cupones dan 4,2–4,55 comparando con la simulación 3D y 4,9–5,0 con fórmulas cuasiestáticas; el generador usa 4,5.
- Fuera del generador: una Yagi comercial (mínimo a 2344 MHz), una antena comercial de 868 MHz y un latiguillo RG178.

| Placa (2,4 GHz) | Simulado | Medido | Desvío | Peor S11 en la ISM | ¿≤ −10 dB en toda la ISM? |
|---|---|---|---|---|---|
| Monopolo de Sierpinski | 2476 MHz | 2502 MHz, −34 dB | +1,0 % | −20 dB | Sí |
| Dipolo recto con coaxial | 2464 MHz | 2542 MHz, −33 dB | +3,2 % | −14 dB | Sí |
| Monopolo de Koch con puentes (abiertos) | banda 2181–2484 MHz | banda 2317–≥ 2700 MHz | ~+6 % (borde bajo) | −11 dB | Sí |
| Yagi recta de 2 directores | 2447 MHz, 166 MHz de banda | 2534 MHz, −12 dB, 101 MHz | +3,6 % | −8 dB | No: 2481–2582 MHz |
| Parche rectangular con ranura | 2438 MHz, 41 MHz de banda | 2419 MHz, −12 dB, 21 MHz | −0,8 % | −4 dB | No: 2408–2430 MHz |
| J-pole de Koch | 2460 MHz, −11 dB | no adapta (−0,3 a −1,5 dB) | — | −0,3 dB | No |

## Tipos de antena

66 tipos: **3 medidos**, **21 validados en simulación**, 13 con la banda incompleta, 17 pendientes de validación y 12 que no funcionan.

- **Medida**: hay una placa fabricada y medida con S11 ≤ −10 dB en toda la banda.
- **Validada en simulación**: openEMS la da adaptada (S11 ≤ −10 dB en toda la banda) y radiando; no significa medida.
- **Banda incompleta**: adapta y radia, pero solo en parte de la banda (medido o simulado).
- **Pendiente**: sin simular, con pocas simulaciones o con algo importante sin resolver.
- **No funciona**: simulada; no adapta, no radia o no hace lo que promete.

### Medidos

| Tipo | Clave | Estado |
|---|---|---|
| Dipolo impreso (recto o de Koch) | `dipolo` | Fabricado y medido a 2,4 GHz (28-11, recto con coaxial): 2542 MHz, +3,2 % sobre lo simulado, y S11 ≤ −13 dB en toda la banda ISM. Simulado de 868 MHz a 5,8 GHz |
| Monopolo de Koch | `monopolo_koch` | Fabricado y medido a 2,4 GHz (28-11): S11 ≤ −11 dB en toda la banda ISM; resuena algo más alto que en simulación. Simulado de 868 MHz a 5,8 GHz |
| Monopolo de Sierpinski | `monopolo_sierpinski` | Fabricado y medido a 2,4 GHz (22-11): 2502 MHz, +1,0 % sobre lo simulado, y S11 ≤ −20 dB en toda la banda ISM. Simulado de 868 MHz a 5,8 GHz |

### Validados en simulación

| Tipo | Clave | Estado |
|---|---|---|
| Antena F invertida (J-pole en F) | `ifa` | Validada en simulación (de 868 MHz a 5,8 GHz en FR4; en PTFE a 2,4 GHz, −19 dB) |
| Antena F invertida en meandro (MIFA) | `mifa` | Validada en simulación a 2,4 GHz en FR4: −15,3 dB, banda 2272–2741 MHz, 2,5 dBi, η 89 %. En PTFE no adapta (−3 dB) |
| Antena L invertida (ILA) | `ila` | Validada en simulación a 2,4 GHz en FR4: −17,2 dB, banda 2295–2678 MHz, 2,4 dBi, η 94 %. En PTFE se queda en −7,4 dB |
| Antena PIFA (F invertida plana) | `pifa` | Validada en simulación (868 MHz, 1,2, 2,4 y 5,8 GHz en FR4; en PTFE a 2,4 GHz, −17 dB) |
| Array superdirectivo de dos dipolos alimentados | `array_superdirectivo` | Validada en simulación a 2,4 GHz solo con reflector y 4 dipolos en PTFE de 1,52 mm: −11 dB, 11,7 dBi, η 97 %. En FR4, 8 dBi y η 61 %; sin reflector no funciona |
| Colineal de dipolos en serie (línea microstrip) | `colineal_dipolos` | Validada en simulación (2,4 GHz) |
| Dipolo bowtie (pajarita) | `dipolo_bowtie` | Validada en simulación (bowtie y bowtie de Sierpinski; de 868 MHz a 5,8 GHz) |
| Dipolo con manga (sleeve) | `dipolo_sleeve` | Validada en simulación (de 868 MHz a 5,8 GHz) |
| Dipolo de bigotes (abanico) | `dipolo_bigotes` | Validada en simulación con varias mallas a 2,4 GHz (FR4, −17 a −27 dB; PTFE, −20 a −25 dB); en PTFE, también a 868 MHz y 5,8 GHz |
| Dipolo plegado | `dipolo_plegado` | Validada en simulación a 2,4 GHz en FR4 (−14 dB, 2,0 dBi, η 89 %); en PTFE se queda en −9,2 dB a 2,4 GHz y adapta a 868 MHz (−12 dB) |
| Fuente de Huygens planar (dipolo + bucle) | `huygens_planar` | Validada en simulación a 2,4 GHz con el bucle parásito: FR4 −12 dB, 4,0 dBi, η 91 %; PTFE −12 a −18 dB, 3,4 dBi. El bucle conectado no funciona |
| J-pole impresa | `jpole` | Validada en simulación (de 868 MHz a 2,4 GHz; a 2,4 GHz, justa: de −6 a −12 dB según la malla). Sin masa: el cable influye |
| Log-periódica de dipolos | `lpda` | Validada en simulación a 2,4 GHz: FR4 −16,6 dB, 6,9 dBi, η 84 %; PTFE −17 a −27 dB con tres mallas, 7,0–7,5 dBi |
| Monopolo de punta de flecha de Sierpinski | `monopolo_flecha` | Validada en simulación a 2,4 GHz con la iteración 1 (las iteraciones 2 y 3 no adaptan) |
| Monopolo en meandro (referencia compacta) | `monopolo_meandro` | Validada en simulación (de 868 MHz a 5,8 GHz) |
| Monopolo recto (referencia) | `monopolo_recto` | Validada en simulación (de 868 MHz a 5,8 GHz) |
| Panel de dipolos 2×2 / 4×4 sobre reflector (directivo) | `panel_dipolos` | Validada en simulación (2×2 con dipolos o Sierpinski, 2,4 GHz) |
| Parche casi cuadrado (circular, sonda en la diagonal) | `parche_casi_cuadrado` | Validada en simulación a 2,4 GHz en FR4, con una sola malla: banda 2380–2538 MHz, circular a izquierdas con razón axial de 3,3 dB, 3,1 dBi, η 50 %. En PTFE no adapta (−6,4 dB) |
| Superdirectiva de dos tiras | `superdirectiva` | Validada en simulación a 2,4 GHz: en FR4 −13,6 dB, 5,3 dBi y haz hacia −y; en PTFE −10 a −18 dB según la malla, 4,5 dBi y haz hacia +y |
| Vivaldi antipodal | `vivaldi` | Validada en simulación (2,4 GHz en dos perfiles, banda ancha y alta ganancia; 5,8 GHz) |
| Yagi supergain (directores muy juntos) | `yagi_supergain` | Validada en simulación: a 2,4 GHz −12,5 dB, 5,3 dBi, η 90 %; a 868 MHz −24 dB, 5,2 dBi. A 5,8 GHz el haz sale hacia atrás |

### Con la banda incompleta

| Tipo | Clave | Estado |
|---|---|---|
| Colineal Franklin (horquillas) | `colineal_franklin` | Simulada a 2,4 GHz: adapta en 62 MHz, sin cubrir la ISM, y con poca ganancia (~2,8 dBi) |
| Monopolo de dos tiras (dos bandas) | `monopolo_bibanda` | Simulado: la banda de 2,4 GHz va (FR4, −10 a −13 dB con cuatro mallas), pero la de 5–6 GHz no (−3 dB): todavía no es de dos bandas |
| Monopolo plano de banda ancha (UWB) | `monopolo_uwb` | Simulado: a 2,4 GHz −18 dB, 3,2 dBi, η 97 %; en banda ancha se queda en −8,6 dB entre 5 y 8 GHz |
| Parche circular (modo TM11) | `parche_disco` | Simulado a 2,4 GHz en FR4: adapta de 2401 a 2465 MHz (−20,5 dB, 2,9 dBi, η 49 %), sin cubrir toda la ISM; en PTFE no adapta |
| Parche con parásito acoplado (alternativa plana al apilado) | `parche_apilado` | Simulado a 2,4 GHz: en PTFE adapta de 2425 a 2465 MHz (7,3 dBi, η 91 %), sin cubrir la ISM; en FR4 no adapta (−2,8 dB) |
| Parche con parásito acoplado por el borde (sonda o muesca) | `parche_gap` | Simulado a 2,4 GHz: en PTFE de 1,52 mm adapta en 40–70 MHz según la malla (7,7 dBi, η 93 %, haz a 15°), sin cubrir toda la ISM; en FR4 η 37 % |
| Parche de Minkowski | `parche_minkowski` | Simulado a 2,4 GHz: adapta en ~40 MHz con η ~33 % en FR4; en PTFE η 89 % pero no adapta (−3,4 dB) |
| Parche de polarización circular (esquinas cortadas, sonda) | `parche_cp_truncado` | Simulado a 2,4 GHz en FR4: adapta de 2421 a 2533 MHz (−13,0 dB, 3,4 dBi, η 52 %), circular a derechas con razón axial de 2,7 dB; el corte es crítico. En PTFE no adapta |
| Parche en E (sonda) | `parche_e` | Simulado a 2,4 GHz en FR4: adapta de 2421 a 2482 MHz (−19 dB, 3,8 dBi, η 54 %), sin cubrir toda la ISM; en PTFE, −7,5 dB en el peor punto, 7 dBi y η 94 % |
| Parche rectangular (referencia) | `parche_rectangular` | Fabricado y medido a 2,4 GHz (28-11): 2419 MHz, −0,8 % sobre lo simulado, pero con 21 MHz de banda no cubre la ISM. A 5,8 GHz con ranura sí adapta (solo simulado) |
| Parche rectangular con sonda | `parche_sonda` | Simulado a 2,4 GHz en FR4: adapta de 2422 a 2487 MHz (−17,6 dB, 3,5 dBi, η 52 %), sin cubrir toda la ISM; en PTFE no adapta |
| Parche triangular equilátero (sonda) | `parche_triangular` | Simulado a 2,4 GHz en FR4: adapta de 2393 a 2456 MHz (−15,0 dB, 2,5 dBi, η 47 %), sin cubrir toda la ISM; en PTFE no adapta |
| Yagi impresa de doble cara con boom (directiva) | `yagi_boom` | Fabricada y medida a 2,4 GHz (22-11, recta): 2534 MHz, +3,6 % sobre lo simulado, y −8 dB en la parte baja de la ISM. En simulación adapta a 868 MHz, 2,4 y 5,8 GHz (en PTFE, −19 dB y 5,8 dBi) |

### Pendientes de validación

| Tipo | Clave | Estado |
|---|---|---|
| Antena de ranura | `antena_ranura` | Simulada a 2,4 GHz en FR4: optimizada llega a −24,7 dB en toda la ISM (4,8 dBi, η 73 %, una sola malla), pero los valores por defecto aún no son esos. En PTFE no adapta (−3,7 dB) |
| Array de parches 2×2 / 4×4 (directivo) | `array_parches` | Sin terminar de validar: en FR4 resuena un 16 % baja con η ~22 %; en PTFE solo hay un punto, sin centrar (−0,1 dB) |
| Array de parches en serie | `array_serie` | Simulado a 2,4 GHz: en FR4 adapta (−15,8 dB) pero con η 32 %; en PTFE de 1,65 mm, −10,5 dB justos, 9,8 dBi y η 90 %, con el haz a 24° y una sola malla |
| Bobina RFID de 13,56 MHz (NFC / HF) | `bobina_nfc` | Cálculo con la fórmula de Mohan (02-12), sin simular ni medir; Q y capacidad parásita orientativas |
| Bucle impreso (pequeño, con condensador y red en π) | `bucle` | Simulado (868 MHz y 2,4 GHz): adapta con la red en L calculada; η ~40–50 %, banda estrecha |
| Dipolo en V (dos alas) | `diedro` | Simulado a 2,4 GHz con una sola malla (alas de 15 a 40°: −16 a −20 dB, 2,4–2,8 dBi); la unión soldada no está modelada |
| Espiral de Arquímedes | `espiral` | Simulada a 2,4 GHz (24-11): radio de 27,7 mm, razón axial 0,9 dB, η 86 %; adapta con una bobina en serie de 3,5 nH (−19,8 dB por circuito, sin comprobar en FDTD ni medido) |
| Etiqueta RFID UHF (868/915 MHz) | `etiqueta_uhf` | Recién añadida (02-12): geometría y figura de mérito, sin simular ni medir |
| Hélice cuadrifilar en flex (GPS) | `helice_cuadrifilar` | Solo geometría, vista 3D y tira de flex: no se simula desde la interfaz |
| Hélice de modo normal en flex | `helice_normal` | Simulada a 2,4 GHz sin centrar: no adapta (−2 a −6 dB) |
| J-pole de Koch (fractal) | `jpole_koch` | La placa de 2,4 GHz, fabricada y medida (28-11), no adapta (−0,3 a −1,5 dB). Hay diseños optimizados solo simulados. A 868 MHz y 1,2 GHz adapta en simulación |
| Monopolo UWB con línea coplanar (CPW) | `uwb_cpw` | Recién añadido, sin simular ni validar: falta el puerto coplanar en el simulador |
| Moxon (rectángulo directivo) | `moxon` | Simulado a 2,4 GHz: con los valores por defecto −3,6 dB; optimizado a mano −16,9 dB, 5,6 dBi, F/B 19 dB con tres mallas. Los valores por defecto aún no son los optimizados. En PTFE no adapta (−4,3 dB) |
| Quasi-Yagi impresa con dipolo de Koch (directiva) | `yagi_koch` | Con Koch (por defecto) radia hacia atrás. Recta (iteración 0) y optimizada: −9,7 dB y 6,8 dBi en FR4, −11,5 dB y 7,7 dBi en PTFE, con una sola malla |
| Reflector de esquina (dipolo + 2 placas) | `reflector_esquina` | Una sola simulación a 2,4 GHz, con 90° (−14 dB, 11 dBi, η 95 %); falta repetirla con otras mallas |
| Torniquete (dipolos cruzados) | `torniquete` | Simulado a 2,4 GHz: adapta (FR4 −17 dB; PTFE −16 a −24 dB con tres mallas), pero la razón axial es de 9–13 dB: no da polarización circular |
| Yagi en cruz (dos placas encajadas) | `yagi_cruz` | Solo geometría y vista 3D: dos placas con dos conectores, no se simula desde la interfaz |

### No funcionan

| Tipo | Clave | Estado |
|---|---|---|
| Array de 2 dipolos bowtie con línea de retardo | `array_fase` | Simulado (17-11): sin desfase adapta (−12 dB, 3,3 dBi), pero el retardo no inclina el haz y lo desadapta |
| Colineal coaxial impresa (COCO) | `colineal_coco` | No adapta bien ni radia con eficiencia en FR4 (−4 dB, η 24–35 %) |
| Monopolo de Hilbert | `monopolo_hilbert` | No funciona sin red en π |
| Par de bucles superdirectivo | `bucles_superdirectivos` | Simulada (06-12): R de entrada de 2–9 Ω, no adapta |
| Parche circular (doble alimentación) | `parche_cp` | No adapta: a 2,4 GHz −1,2 dB (η 7,5 %); centrado en GNSS L1 (24-11) −5,4 dB, Z ≈ 20 Ω, η 26 % y razón axial de 10 dB. La alimentación por dos bordes está por revisar |
| Parche con ranura en U | `parche_ranura` | No adapta en simulación: −4,1 dB en FR4 (η 29 %) y −1,5 dB en PTFE (η 83 %) |
| Parche con ranura en U (sonda) | `parche_u` | No adapta en simulación: −5,6 dB en FR4 de 1,6 mm y −4,8 dB en PTFE (η 92 %, 6,5 dBi) |
| Parche de polarización circular (esquinas cortadas) | `parche_circular` | No adapta ni da polarización circular en simulación (FR4: −4 a −6 dB, razón axial ≥ 6 dB; PTFE: −3,7 dB) |
| Parche de λ/4 con vías (mitad de área) | `parche_corto` | Simulado a 2,4 GHz: en FR4 adapta en ~40 MHz pero casi no radia (η 32 %, −0,4 dBi); en PTFE η 90 % pero no adapta (−2,7 dB) |
| Ranura anular alimentada por microstrip | `ranura_anular` | No adapta en simulación (−5,6 dB en FR4 y −5,0 dB en PTFE), aunque radia bien (~4 dBi, η ≥ 90 %) |
| Ranuras en guía SIW | `antena_siw` | Simulada a 2,4 GHz: en FR4 adapta pero con η 12 %; en PTFE η 78 % y 7,7 dBi, pero no adapta (−2,1 dB) |
| Yagi bibanda (2,4 + 5,8 GHz en una placa) | `yagi_bibanda` | Simulada (24-11): a 5,8 GHz adapta (−10,5 a −20,5 dB) pero a 2,4 GHz no (−1,7 dB en 9 variantes): el tramo de línea hasta el dipolo alto hace de stub sobre el bajo |

## Límites conocidos

- **Unión soldada de la colineal modular**: no está simulada (la cadena se simula como una pieza) ni medida; la cola de milano no se ha probado en una placa real y no se ha consultado a JLC el ancho mínimo de las ranuras fresadas.
- **Colineal modular a 868 MHz**: sin centrar (resuena a 1034 MHz); solo está centrada a 2,4 GHz.
- **Red de adaptación en π**: −38 dB por circuito frente a −10 dB en la FDTD con los mismos componentes (F4.1 sin resolver). Se fía más de la FDTD.
- **Bibandas** (`multibanda` = 1 en J-pole e IFA): dependen de la malla; ninguna cumple −8 dB en las dos bandas con tres pasos de malla distintos.
- **Importación de placas KiCad** y **zona de exclusión de la huella integrada**: sin probar con una placa real ni con KiCad con interfaz.
- **εr del FR4 de 4 capas** (4,4 de la calculadora de JLC, la web de JLC da 4,6): por comprobar.
- **Parches**: la banda en FR4 de 1,6 mm (40–80 MHz en simulación, 21 MHz en la placa medida) no cubre los 83,5 MHz de la ISM; la eficiencia ronda el 50 %. El PTFE la sube al ~90 % y la ganancia de ~3,5 a ~7 dBi, pero no ensancha la banda.
- **Dependencia de la malla**: la frecuencia simulada se mueve un 2–4 % con el paso. La mayoría de los tipos validados están comprobados con una sola malla o dos; lo dice su comentario cuando importa.
- **Antenas sin masa** (dipolos, J-pole): el cable forma parte de la antena. Es la explicación más probable de la J-pole de Koch que no adapta, sin demostrar.
- **5,8 GHz**: 13 tipos adaptan en simulación con el diseño centrado; las estimaciones de tamaño no están calibradas a esa frecuencia.
- **Marcas y puentes de ajuste**: en el Koch medido, cerrar un puente baja la frecuencia un 2–3 %, menos de la mitad de lo que calcula el programa.
- **Eficiencia y ganancia de la colineal modular en FR4**: no suben con más de 4 módulos (en RO4350B sí).
- **Antena de chip** (F3.8): sin modelo del fabricante; no se ha simulado.

## Cómo se comprueba

- `python -m pytest pruebas` (sin openEMS, ~1 min): geometría, exportación, tamaños iniciales, idiomas, método de momentos de hilos, optimización, y `pruebas/test_verdad.py` (el generador frente a fórmulas de libro: microstrip de Hammerstad, dipolo, monopolo y parche por el modelo de la cavidad).
- `python herramientas/comprobar_tipos.py` (minutos, KiCad): genera y exporta los tipos a 868 y 2441,75 MHz en FR4 y pasa el DRC. Va en la CI. Con `--sustrato` lo hace en otro material (en PTFE no va en la CI).
- `python herramientas/verdad.py` (openEMS, minutos): simula un dipolo, un monopolo y un parche y los compara con el libro. **No** va en la CI; se pasa antes de una release.
- `herramientas/validar_lote`, `barrido.py` y `campana.py`: las simulaciones de validación de cada tipo; los resultados están en `docs/desarrollo/barridos_gpu.md`, `resultados_07-11.md` y `campana_18-22-12.md`.
- La simulación nunca devuelve un resultado analítico si falla: `simular` lanza el error, y los avisos (η < 10 %, S11 plano, malla sensible) salen en el resultado.
