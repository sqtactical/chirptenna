# Estado real de Chirptenna

*Archivo generado por `herramientas/estado_real.py` a partir de `antenas/problemas.ESTADO`; no se edita a mano.*

## Qué está medido

- Ninguna placa fabricada se ha medido todavía. Los cupones de εr (`cupon/`) y las primeras antenas de 2,4 GHz están pedidos a JLCPCB; hasta que lleguen y se midan con el NanoVNA, todo lo de abajo es **simulación**.
- Lo que sí está medido: el NanoVNA (calibración OSL + THRU, `vna/`) y el latiguillo; nada del generador.

## Tipos de antena

66 tipos: **33 validados en simulación**, 22 pendientes de validación y 11 que no funcionan. «Validada» significa que openEMS la da adaptada (S11 ≤ −10 dB en la banda) y radiando; no significa medida.

### Validados en simulación

| Tipo | Clave | Estado |
|---|---|---|
| Antena F invertida (J-pole en F) | `ifa` | Validada en simulación (de 868 MHz a 5,8 GHz) |
| Antena F invertida en meandro (MIFA) | `mifa` | Validada en simulación a 2,4 GHz en FR4 (10-12): −15,9 dB, banda 2272–2741 MHz, 3 dBi, η 89 %; sin medir |
| Antena L invertida (ILA) | `ila` | Validada en simulación a 2,4 GHz en FR4 (10-12), optimizada con el modo bayesiano: −17,2 dB, banda 2295–2678 MHz, 2,7 dBi, η 94 %; sin medir |
| Antena PIFA (F invertida plana) | `pifa` | Validada en simulación (868 MHz, 2,4 y 5,8 GHz) |
| Array superdirectivo de dos dipolos alimentados | `array_superdirectivo` | Validado en simulación a 2,4 GHz solo con reflector y 4 dipolos en PTFE ZYF265D de 1,52 mm (07-12): −20,6 dB, 11,8 dBi, η 97 %; en FR4 η 60 %; sin reflector no funciona; sin medir |
| Colineal de dipolos en serie (línea microstrip) | `colineal_dipolos` | Validada en simulación (2,4 GHz) |
| Dipolo bowtie (pajarita) | `dipolo_bowtie` | Validada en simulación (bowtie y bowtie de Sierpinski; de 868 MHz a 5,8 GHz) |
| Dipolo con manga (sleeve) | `dipolo_sleeve` | Validada en simulación (de 868 MHz a 5,8 GHz) |
| Dipolo de bigotes (abanico) | `dipolo_bigotes` | Validado en simulación a 2,4 GHz (06-12): 5 bigotes por lado, comprobado con malla fina; sin medir |
| Dipolo impreso (recto o de Koch) | `dipolo` | Validada en simulación (recto y Koch; de 868 MHz a 5,8 GHz) |
| Dipolo plegado | `dipolo_plegado` | Validado en simulación a 2,4 GHz: −16,4 dB, banda 2305–2637 MHz, 2 dBi, η 89 %; sin medir |
| Fuente de Huygens planar (dipolo + bucle) | `huygens_planar` | Validada en simulación a 2,4 GHz en FR4 (07-12) solo con el bucle parásito: −16,9 dB, 4,4 dBi, η 91 %, haz hacia +y; el bucle conectado no funciona; sin medir |
| J-pole de Koch (fractal) | `jpole_koch` | Validada en simulación (868 MHz y 1,2 GHz; 2,4 GHz casi) |
| J-pole impresa | `jpole` | Validada en simulación (de 868 MHz a 2,4 GHz) |
| Log-periódica de dipolos | `lpda` | Validada en simulación a 2,4 GHz: −22,7 dB, banda 2318–2539 MHz, 6,9 dBi, η 84 %; sin medir |
| Monopolo de Koch | `monopolo_koch` | Validada en simulación (de 868 MHz a 5,8 GHz) |
| Monopolo de Sierpinski | `monopolo_sierpinski` | Validada en simulación (de 868 MHz a 5,8 GHz) |
| Monopolo de punta de flecha de Sierpinski | `monopolo_flecha` | Validada en simulación a 2,4 GHz con la iteración 1 (las iteraciones 2 y 3 no adaptan) |
| Monopolo en meandro (referencia compacta) | `monopolo_meandro` | Validada en simulación (de 868 MHz a 5,8 GHz) |
| Monopolo recto (referencia) | `monopolo_recto` | Validada en simulación (de 868 MHz a 5,8 GHz) |
| Panel de dipolos 2×2 / 4×4 sobre reflector (directivo) | `panel_dipolos` | Validada en simulación (2×2 con dipolos o Sierpinski, 2,4 GHz) |
| Parche casi cuadrado (circular, sonda en la diagonal) | `parche_casi_cuadrado` | Validada en simulación a 2,4 GHz en FR4 (10-12), optimizada con el modo bayesiano: −22,3 dB, banda 2380–2538 MHz, polarización circular izquierda con razón axial de 3,3 dB, η 50 %; sin medir |
| Parche circular (modo TM11) | `parche_disco` | Validada en simulación a 2,4 GHz en FR4 (10-12): −20,5 dB, banda 2401–2465 MHz, 6,0 dBi, η 49 %; sin medir |
| Parche con parásito acoplado por el borde (sonda o muesca) | `parche_gap` | Validada en simulación a 2,4 GHz solo en PTFE ZYF265D de 1,52 mm (14-12): −11 a −15 dB con tres mallas, banda 2409–2481 MHz, 8,1 dBi, η 93 %, haz a ~15° del cénit. En FR4 solo da η 37 % (−15,7 dB, haz a 24°); sin medir |
| Parche de polarización circular (esquinas cortadas, sonda) | `parche_cp_truncado` | Validada en simulación a 2,4 GHz en FR4 (10-12): −13,0 dB, banda 2421–2533 MHz, RHCP con razón axial de 2,7 dB, η 52 %; el corte es crítico (±20 % lo sube a 4,5–7 dB); sin medir |
| Parche en E (sonda) | `parche_e` | Validada en simulación a 2,4 GHz en FR4 (10-12), optimizada con el modo bayesiano: −13,8 dB, banda 2421–2482 MHz, 6,5 dBi, η 54 %; sin medir |
| Parche rectangular (referencia) | `parche_rectangular` | Validada en simulación (banda estrecha; a 5,8 GHz con ranura) |
| Parche rectangular con sonda | `parche_sonda` | Validada en simulación a 2,4 GHz en FR4 (10-12): −17,6 dB, banda 2422–2487 MHz, 6,3 dBi, η 52 %; sin medir |
| Parche triangular equilátero (sonda) | `parche_triangular` | Validada en simulación a 2,4 GHz en FR4 (10-12): −15,0 dB, banda 2393–2456 MHz, 5,8 dBi, η 47 %, con la sonda a 3 mm de la base; sin medir |
| Superdirectiva de dos tiras | `superdirectiva` | Validada en simulación a 2,4 GHz en FR4 (07-12): −24,7 dB, 5,9 dBi, η 86 %, haz hacia −y (carga inductiva); sin medir |
| Vivaldi antipodal | `vivaldi` | Validada en simulación (2,4 GHz en dos perfiles, banda ancha y alta ganancia; 5,8 GHz) |
| Yagi impresa de doble cara con boom (directiva) | `yagi_boom` | Validada en simulación con elementos rectos (868 MHz, 2,4 y 5,8 GHz) |
| Yagi supergain (directores muy juntos) | `yagi_supergain` | Validada en simulación a 2,4 GHz (06-12): −12,4 dB, banda 2365–2535 MHz, 5,7 dBi, η 89 %, haz hacia delante; sin medir |

### Pendientes de validación

| Tipo | Clave | Estado |
|---|---|---|
| Antena de ranura | `antena_ranura` | Simulada a 2,4 GHz: −10,7 dB justos (banda 2364–2479 MHz, 4,7 dBi, η 73 %); sin medir |
| Array de 2 dipolos bowtie con línea de retardo | `array_fase` | Sin simular ni validar (dos dipolos con línea de retardo) |
| Array de parches 2×2 / 4×4 (directivo) | `array_parches` | Pendiente de validación |
| Array de parches en serie | `array_serie` | Simulado en FR4 (02-12): adapta (−15,8 dB, 2375–2533 MHz) pero η 32 % y 6,4 dBi: la pérdida del FR4 no deja nada útil; falta probarlo en PTFE |
| Bobina RFID de 13,56 MHz (NFC / HF) | `bobina_nfc` | Cálculo con la fórmula de Mohan (02-12), sin simular ni medir; Q y capacidad parásita orientativas |
| Bucle impreso (pequeño, con condensador y red en π) | `bucle` | Simulado (868 MHz y 2,4 GHz): adapta con la red en L calculada; η ~40–50 %, banda estrecha |
| Colineal Franklin (horquillas) | `colineal_franklin` | Adapta, pero con poca banda y poca ganancia |
| Dipolo en V (dos alas) | `diedro` | Sin simular ni validar (tres placas; modelo de placas giradas) |
| Espiral de Arquímedes | `espiral` | Simulada a 2,4 GHz (24-11): radio de 27,7 mm, razón axial 0,9 dB, η 86 %; adapta con una bobina en serie de 3,5 nH (−19,8 dB por circuito, sin comprobar en FDTD ni medido) |
| Etiqueta RFID UHF (868/915 MHz) | `etiqueta_uhf` | Recién añadida (02-12): geometría y figura de mérito, sin simular ni medir |
| Hélice cuadrifilar en flex (GPS) | `helice_cuadrifilar` | Solo geometría, vista 3D y tira de flex: no se simula desde la interfaz |
| Hélice de modo normal en flex | `helice_normal` | Sin simular ni validar (hilo helicoidal; tira de flex) |
| Monopolo UWB con línea coplanar (CPW) | `uwb_cpw` | Recién añadido, sin simular ni validar: falta el puerto coplanar en el simulador |
| Monopolo de dos tiras (dos bandas) | `monopolo_bibanda` | Simulado a 2,4 GHz (10-12): −12,4 dB, banda 2310–2512 MHz, η 96 %; la banda alta (5,4 GHz) sin comprobar |
| Monopolo plano de banda ancha (UWB) | `monopolo_uwb` | Simulado a 2,4 GHz (23-11): −18,0 dB, banda 1763–3418 MHz, 3,2 dBi, η 97 %. En banda ancha (24-11, radio 14,2 mm): de 2,4 a 8 GHz S11 ≤ −8,6 dB, sin llegar a −10 dB en 5–8 GHz. Sin medir |
| Moxon (rectángulo directivo) | `moxon` | Simulado a 2,4 GHz: con los valores por defecto −3,6 dB; optimizado a mano (1-12; alimentación frontal con el reflector aislado, pistas distintas y colas inclinadas) −16,9 dB, 5,6 dBi, F/B 19 dB, banda 2358–2636 MHz con tres mallas; sin medir, y los valores por defecto aún no son los optimizados |
| Parche de Minkowski | `parche_minkowski` | Pendiente de validación (eficiencia baja en FR4; en PTFE η 80–90 % pero no adapta: −3,4 dB como mejor de 60 puntos) |
| Parche de λ/4 con vías (mitad de área) | `parche_corto` | Simulado (10-12): −9,6 dB justos con la resonancia un 8 % alta (2659 MHz), 4,5 dBi, η 32 %; falta recentrar el largo |
| Ranuras en guía SIW | `antena_siw` | Simulada en FR4 a 2,4 GHz (02-12): adapta (−14,5 dB) pero η 13 % y 0,2 dBi: no sirve en FR4; falta probarla en PTFE |
| Reflector de esquina (dipolo + 2 placas) | `reflector_esquina` | Sin simular ni validar (tres placas; modelo de placas giradas) |
| Torniquete (dipolos cruzados) | `torniquete` | Simulado a 2,4 GHz: −21,8 dB, η 97 %, pero razón axial de 12 dB: adapta sin dar polarización circular; la asimetría con el largo recentrado no lo arregla (24-11): hace falta un retardo real |
| Yagi en cruz (dos placas encajadas) | `yagi_cruz` | Solo geometría y vista 3D: dos placas con dos conectores, no se simula desde la interfaz |

### No funcionan

| Tipo | Clave | Estado |
|---|---|---|
| Colineal coaxial impresa (COCO) | `colineal_coco` | No adapta bien ni radia con eficiencia en FR4 (−4 dB, η 24–35 %) |
| Monopolo de Hilbert | `monopolo_hilbert` | No funciona sin red en π |
| Par de bucles superdirectivo | `bucles_superdirectivos` | Simulada (06-12): R de entrada de 2–9 Ω, no adapta; sin medir |
| Parche circular (doble alimentación) | `parche_cp` | No adapta: a 2,4 GHz −1,2 dB (η 7,5 %); centrado en GNSS L1 (24-11) −5,4 dB, Z ≈ 20 Ω, η 26 % y razón axial de 10 dB. La alimentación por dos bordes está por revisar |
| Parche con parásito acoplado (alternativa plana al apilado) | `parche_apilado` | No adapta en simulación (−0,6 dB, η 7 %) |
| Parche con ranura en U | `parche_ranura` | No adapta en FR4 (02-12): mejor de 45 puntos −4,1 dB, η 29 %; falta probarlo en PTFE |
| Parche con ranura en U (sonda) | `parche_u` | No adapta (10-12 y 18-12): en FR4 de 1,6 mm −5,6 dB como mejor de 40 puntos; en PTFE ZYF265D de 1,52 mm η 92 % y 6,5 dBi pero −4,8 dB como mejor de 100 puntos (−8,1 dB solo en el objetivo) |
| Parche de polarización circular (esquinas cortadas) | `parche_circular` | No adapta ni da polarización circular en simulación (−4 a −6 dB, razón axial ≥ 6 dB) |
| Quasi-Yagi impresa con dipolo de Koch (directiva) | `yagi_koch` | No funciona: radia hacia atrás |
| Ranura anular alimentada por microstrip | `ranura_anular` | No adapta (10-12): −5,9 dB como mejor de 35 puntos (η 90 %, 4 dBi); falta probarla con otra alimentación |
| Yagi bibanda (2,4 + 5,8 GHz en una placa) | `yagi_bibanda` | Simulada (24-11): a 5,8 GHz adapta (−10,5 a −20,5 dB) pero a 2,4 GHz no (−1,7 dB en 9 variantes): el tramo de línea hasta el dipolo alto hace de stub sobre el bajo |

## Límites conocidos

- **Unión soldada de la colineal modular**: no está simulada (la cadena se simula como una pieza) ni medida; la cola de milano no se ha probado en una placa real y no se ha consultado a JLC el ancho mínimo de las ranuras fresadas.
- **Colineal modular a 868 MHz**: sin centrar (resuena a 1034 MHz); solo está centrada a 2,4 GHz.
- **Red de adaptación en π**: −38 dB por circuito frente a −10 dB en la FDTD con los mismos componentes (F4.1 sin resolver). Se fía más de la FDTD.
- **Bibandas** (`multibanda` = 1 en J-pole e IFA): dependen de la malla; ninguna cumple −8 dB en las dos bandas con tres pasos de malla distintos.
- **Importación de placas KiCad** y **zona de exclusión de la huella integrada**: sin probar con una placa real ni con KiCad con interfaz.
- **εr del FR4 de 4 capas** (4,4 de la calculadora de JLC, la web de JLC da 4,6): por comprobar.
- **Parches**: la banda de ~36 MHz en FR4 no cubre la ISM de 2,4 GHz; la eficiencia en FR4 ronda el 47 %.
- **Eficiencia y ganancia de la colineal modular en FR4**: no suben con más de 4 módulos (en RO4350B sí).
- **Antena de chip** (F3.8): sin modelo del fabricante; no se ha simulado.

## Cómo se comprueba

- `python -m pytest pruebas` (sin openEMS, < 5 s): geometría, exportación, tamaños iniciales, idiomas, método de momentos de hilos, optimización, y `pruebas/test_verdad.py` (el generador frente a fórmulas de libro: microstrip de Hammerstad, dipolo, monopolo y parche por el modelo de la cavidad).
- `python herramientas/comprobar_tipos.py` (~2 min, KiCad): genera y exporta los tipos a 868 y 2441,75 MHz y pasa el DRC. Va en la CI.
- `python herramientas/verdad.py` (openEMS, minutos): simula un dipolo, un monopolo y un parche y los compara con el libro. **No** va en la CI; se pasa antes de una release.
- `herramientas/validar_lote`, `barrido.py` y `campana.py`: las simulaciones de validación de cada tipo; los resultados están en `docs/desarrollo/barridos_gpu.md` y `resultados_07-11.md`.
- La simulación nunca devuelve un resultado analítico si falla: `simular` lanza el error, y los avisos (η < 10 %, S11 plano, malla sensible) salen en el resultado.
