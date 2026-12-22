# Placas pedidas a JLC (2,4 GHz) y guion de medida

Pedido de la serie Y52–Y62 de JLCPCB (FR4 de 1,6 mm, HASL, 5 unidades de cada una), estado «Shipped» el 08-11-2026. Los diseños salen de
`salidas/pedido_2G4/<diseño>/` (cada carpeta tiene su `ficha.json` con la clave y los parámetros exactos, el `.kicad_pcb`, los Gerber y
el zip de JLC; `salidas/` es local y no va al repositorio). Se exportaron **antes de añadir el logo**, así que las placas no lo llevan.

## Resumen (22-12-2026)

Seis antenas medidas, una unidad de cada una, solo S11. Recalculado el 22-12 desde los `.s1p` con el mismo criterio para todas (mínimo, borde de la banda a −10 dB y peor
punto de 2400–2483,5 MHz); donde las notas de más abajo den otra cifra, vale esta tabla.

| Placa | Mínimo medido | Simulado | Desvío | S11 en 2441,75 MHz | Peor S11 en la ISM | Banda −10 dB | ¿Cubre la ISM? |
|---|---|---|---|---|---|---|---|
| Y56 Sierpinski | 2502 MHz, −34,3 dB | 2476 MHz | +1,0 % | −24,9 dB | −20,1 dB | 2269–≥ 2700 MHz | Sí |
| Y59 dipolo con coaxial | 2542 MHz, −32,9 dB | 2464 MHz | +3,2 % | −15,7 dB | −13,6 dB | 2224–2671 MHz | Sí |
| Y57 Koch, puentes abiertos | sin mínimo por debajo de 2,7 GHz | banda 2181–2484 MHz | ~+6 % en el borde bajo | −12,0 dB | −11,4 dB | 2317–≥ 2700 MHz | Sí |
| Y54 Yagi, 2 directores | 2534 MHz, −12,1 dB | 2447 MHz | +3,6 % | −9,0 dB | −8,0 dB | 2481–2582 MHz | No |
| Y55 parche | 2419 MHz, −12,0 dB | 2438 MHz | −0,8 % | −8,1 dB | −3,6 dB | 2408–2430 MHz | No |
| Y58 J-pole de Koch | — | 2460 MHz | — | −0,3 a −1,5 dB en la banda | −0,3 dB | no hay | No |

- **Criterio de la fase 1** (≤ 2 % de desvío en 5 de 7): lo cumplen 2 de 6, el Sierpinski y el parche. No se cumple.
- **Tendencia**: las que radian por el aire salen altas (+1 a +6 %) y el parche, que depende de la εr, un poco bajo. Una εr distinta no explica las dos cosas a la vez.
- **Puentes del Koch**: cerrar uno baja la frecuencia un 2–3 %, no el 6,3 % que calcula el programa. Con los puentes abiertos es como mejor cubre la ISM.
- **Falta**: repetir la Yagi y la J-pole con ferrita y otro cable, medir una segunda unidad de cada placa (para separar el diseño de la soldadura) y cualquier medida de ganancia.

## Qué se ha pedido

| Pedido JLC | Placa | Qué es | Simulado (ficha original) | Re-simulado hoy (`verificacion.json`) |
|---|---|---|---|---|
| Y52 | `cupon_A_JLC` | cupón de εr: anillos resonantes de 868 MHz y 2,4 GHz | — | — |
| Y53 | `cupon_B_JLC` | cupón de εr: anillo de 5,8 GHz, líneas abiertas y en L, CPWG, microstrip de 100 Ω | — | — |
| Y54 | `yagi_recta_2dir_2G4` | Yagi con boom, elementos rectos, 2 directores (49 × 100 mm) | 2445 MHz, S11 −19,7 dB, 7,2 dBi, η 75 % | — |
| Y55 | `parche_rectangular_2G4` | parche rectangular (56 × 64 mm) | 2434 MHz, −12,6 dB, 2,9 dBi, η 47 % | 2438 MHz, banda 2417–2458 MHz, −13,1 dB |
| Y56 | `monopolo_sierpinski_2G4` | monopolo de Sierpinski (25 × 43 mm) | 2462 MHz, −59 dB, 2,2 dBi, η 94 % | 2430 MHz, −22,9 dB |
| Y57 | `monopolo_koch_2G4_ajustable` | monopolo de Koch con marcas de corte (16 × 51 mm) | 2328 MHz (largo a propósito, se recorta), −28 dB, 2,0 dBi | 2343 MHz, −13,1 dB a 2441 MHz |
| Y58 | `jpole_koch_2G4` | J-pole de Koch (21 × 79 mm) | 2460 MHz, −12,5 dB, 2,2 dBi, η 86 % | 2460 MHz, banda 2432–2489 MHz, −11,4 dB |
| Y59 | `dipolo_coaxial_2G4` | dipolo con coaxial soldado al centro (48 × 9 mm) | 2464 MHz, −39 dB, 1,8 dBi, η 96 % | — |
| Y62 | `Albatastic_StickTracker` | no es de este proyecto (otra placa del usuario) | — | — |

## Medidas con el NanoVNA (22-11-2026)

Con latiguillos (sin ferrita confirmada), calibración amplia `completa_50k_2700M` (la del usuario de 2,35–2,5 GHz coincide en Γ a 0,03 rms). Datos en `vna/medidas/<diseño>_cal_*` (local).

| Placa | Medido | Simulado (εr 4,5, `predicciones_2G4.md`) | Desvío |
|---|---|---|---|
| Y54 Yagi 2 directores | mínimo 2534 MHz, −12,1 dB; banda −10 dB 2489–2577 MHz (88 MHz) | 2447 MHz, −17,6 dB; banda 2365–2531 MHz (166 MHz) | +3,6 % en f; banda más estrecha y peor adaptación |
| Y56 Sierpinski | mínimo 2502 MHz, −34,3 dB (ruido ±3 dB); banda −10 dB desde 2274 MHz hasta ≥ 2700 MHz | 2476 MHz (centro de banda); banda 2186–2803 MHz | +1,0 % en f |
| Y57 Koch ajustable (28-11, una placa, tal como llega: sin cortar y con los 3 puentes de estaño abiertos) | S11 ≤ −10 dB de 2325 a ≥ 2700 MHz; −11,8 dB (40 − j22 Ω) en 2441,75 MHz; mínimo −15,6 dB en el borde del rango (2695 MHz); X < 0 en todo el rango (la resonancia queda por encima de 2,7 GHz) | 2343 MHz (largo a propósito, se recorta), −13,1 dB a 2441 MHz | borde inferior de la banda ~+6 % (2317 frente a 2181 MHz). El «≥ +15 %» que ponía aquí comparaba con un mínimo que cae fuera del rango del NanoVNA: no se sostiene |
| Y57 con el puente 1 cerrado (28-11) | mínimo −12,9 dB a 2320 MHz; −12,2 dB (47 − j24 Ω) a 2350; −8,9 dB a 2450; X < 0 en todo el rango; la curva se desplaza ~65 MHz (~3 %) hacia abajo, la mitad de los 6,3 % de la ficha | — | — |
| Y57 con los puentes 1 y 2 cerrados (28-11) | mínimo −12,2 dB a 2280 MHz; banda −10 dB 2221–2339 MHz (118 MHz); −7,4 dB (41 − j42 Ω) en 2441,75 MHz; X < 0 en todo el rango. El mínimo bajó 40 MHz (~1,7 %) con el segundo puente; en total ~2,5–3 % con dos, frente al 6,3 % por puente de la ficha. Con los puentes abiertos era mejor para la ISM (−11,8 dB en 2441,75 MHz) | — | — |
| Y59 Dipolo con coaxial (28-11, una placa) | mínimo 2542 MHz, −32,9 dB (48 + j0 Ω); banda −10 dB 2224–2671 MHz (447 MHz); −15,5 dB (57 − j17 Ω) en 2441,75 MHz | 2464 MHz, −39 dB | +3,2 % en f (como la Yagi: resuena por encima); cubre la ISM de 2,4 GHz |
| Y58 J-pole de Koch (28-11, una placa; soldadura revisada, fotos de la toma, ferrita en el cable sin cambio) | **sin banda a −10 dB**: |S11| entre −0,3 y −1,5 dB de 2,2 a 2,5 GHz; el mejor valor, −4,0 dB en 1801 MHz. Antirresonancia (X cambia de signo, R ≈ 600 Ω) en **~2185 MHz**; la impedancia medida a través de 15 cm de coaxial sin de-embeber da R ≈ 2 Ω fuera de ella, que solo indica |Γ| ≈ 1 | 2460 MHz, banda 2432–2489 MHz, −11,4 dB. Re-simulación hoy de la geometría exacta (`ficha.json`, malla 0,40 mm): pico de R ≈ 36 Ω hacia 2,42 GHz, mínimo −11,0 dB a 2450 MHz, banda 2432–2469 MHz | El modo principal coincide (simulado: pico de R ≈ 330 Ω hacia 1,7 GHz; medido: pico de R ≈ 125 Ω y −6,6 dB a 1750 MHz) y la R de fondo (2–8 Ω) también. El Gerber enviado y el modelo dan lo mismo (`herramientas/simular_gerber.py`: IoU 1,0000, resultados idénticos); el paso de malla mueve el mínimo de S11 entre 2386 y 2528 MHz y −9,2…−11,0 dB (0,25, 0,4, 0,6 y 0,8 mm), así que la simulación es marginal en 2,4 GHz. Las antirresonancias medidas a 1236 y 2185 MHz (R ≈ 600–700 Ω) distan 949 MHz = c/(2·15,8 cm): sospecha de resonancias de modo común del coaxial (no está en la simulación); falta repetir con la ferrita junto a la toma o con otra longitud de cable (el usuario solo tiene 8 cm de coaxial). Simulado el modelo con un hilo PEC de 8 y 13 cm pegado al brazo de malla y saliendo de la placa: el mínimo de S11 empeora de −11,0 dB a −6,9 y −7,5 dB y se mueve de 2450 a 2368 y 2469 MHz (el cable sí pesa; no reproduce los picos de 1236 y 2185 MHz porque no incluye el dieléctrico del coaxial, los adaptadores ni el cuerpo del VNA) |
| Y55 Parche (28-11, una placa, tras repasar la soldadura del SMA) | mínimo 2419 MHz, −12,0 dB (55 + j27 Ω); banda −10 dB 2408–2430 MHz (21 MHz); en 2441,75 MHz queda sobre −7 dB. La primera medida (5 + j18 Ω, −2 dB) era un contacto defectuoso del conector | 2438 MHz, −13,1 dB; banda 2417–2458 MHz (41 MHz) | −0,8 % en f (al revés que Yagi y Sierpinski); banda a la mitad; no cubre la ISM de 2,4 GHz |

### J-pole de Koch (Y58): optimización en simulación (28-11, GPU, sin fabricar ni medir)

Tres tandas con `herramientas/optimizar_jpole_koch.py` (bayesiana: ancho de pista, hueco, toma, largo del radiador, factor del adaptador; en la tercera también iteración y ángulo), `comparar_jpole_recta_koch.py` y `estudio_hueco_jpole_koch.py`. Cada diseño se simula con la malla fija y con un hilo PEC de 8 cm pegado al brazo de malla (el coaxial de medida: la antena no tiene masa); el objetivo es el peor S11 en 2400–2483,5 MHz.

| Diseño | Peor S11 en la banda (mallas 0,25–0,7 mm) | Con cable de 8 cm |
|---|---|---|
| Koch enviada a JLC (pista 1, hueco 1, toma 0,20) | −2 a −7 dB (Z 38 + j24 Ω; mínimo a 2380–2530 MHz) | Z ≈ 12 + j16 Ω, mínimo ≈ −7 dB |
| J-pole recta por defecto (hueco 6 mm) | −6 a −9 dB (resuena ≈ 2,5 % alta) | cambia poco (mínimo −15 a −22 dB) |
| **Koch optimizada** | **−12 a −14 dB** | **−12 a −14 dB** |

- **Diseño optimizado** (iteración 2, ángulo 60°): `ancho_pista` 2,0 mm, `hueco` 1,18 mm, `toma` 0,418, `largo_radiador` ×1,044 (50,6 mm), `factor_adaptador` 1,0875; placa ≈ 20 × 82 mm. Con malla de 0,85 mm baja a ≈ −8 dB (el mismo problema de malla de siempre).
- Una segunda tanda con rangos ampliados (pista hasta 4 mm, toma hasta 0,75, hueco 0,6–4) y una tercera con iteración y ángulo libres **no mejoran** el punto: los cinco mejores se agrupan en pista 1,9–2,15, toma 0,40–0,44, hueco 1,1–1,6. Iteración 1 llega a −11,4 dB; la 3, a −6,7 dB.
- **Hueco** (10 puntos por combinación; toma, adaptador y radiador libres; casos A y B): pista 1 mm → hueco 1,5/3/6 mm: −4,3/−8,8/−10,8 dB; pista 2 mm → −8,4/−10,4/−11,0 dB. Con pista fina agrandar el hueco ayuda mucho (el hueco de 1 mm de JLC era un problema); con pista de 2 mm ayuda poco, y a 6 mm la diferencia sin/con cable llega a 3 dB. El estudio es corto: la optimización completa da −13 dB con hueco 1,2–1,6 mm.
- **Conclusión**: el fractal no es la causa de que la J-pole enviada no adapte; lo es la geometría (pista y hueco de 1 mm, toma baja) y su sensibilidad a la malla y al cable. **Sin medir**: la medida de Y58 mostraba antirresonancias a 1236 y 2185 MHz que ninguna simulación reproduce, y no se sabe si este diseño las evita.

#### Segunda ronda: por iteración y J-pole recta (29-11, GPU, sin fabricar ni medir)

Objetivo mixto = 0,5 × S11 en 2441,75 MHz + 0,5 × peor S11 en 2400–2483,5 MHz, con tres casos (malla 0,4; malla 0,4 + cable de 8 cm; malla 0,55); `optimizar_jpole_koch.py --iteracion N` / `--tipo jpole`, `--afinar`, `--refino 1|2` (rangos de `REFINO`/`REFINO2`, centrados en lo mejor de la pasada anterior). Resultados en `salidas/_barridos/OPT_*`. **El óptimo cambia con la iteración** (sobre todo la toma). Los 36–48 puntos por pasada no garantizan el máximo global.

| Diseño | Mejor (objetivo) | Parámetros |
|---|---|---|
| Iteración 0 (J-pole recta; antes −7,4 dB) | −20,2 dB | pista 1,31, hueco 7,18, toma 0,241, radiador ×1,007, adaptador ×1,015 |
| Iteración 1 (3 pasadas) | −19,6 dB | pista 2,29, hueco 2,35, toma 0,541, radiador ×1,272, adaptador ×1,014 |
| Iteración 2 (`--afinar`) | −21,5 dB | pista 2,007, hueco 2,994, toma 0,380, radiador ×1,114, adaptador ×1,084 |
| Iteración 3 (3 pasadas; la 3.ª no mejora a la 2.ª) | −18,7 dB | pista 1,705, hueco 3,271, toma 0,135, radiador ×1,046, adaptador ×0,973 |

Los de la iteración 1 y la 3 solo mejoraron al ampliar el rango de la toma (el óptimo estaba fuera del primero o pegado al borde).

**Verificación del mejor de cada uno** (mallas 0,3/0,4/0,55/0,7 mm, con y sin cable de 8 cm; `salidas/_barridos/COMPARA_mejores_iteraciones.json`):

| Diseño | Peor borde de banda, mallas 0,3–0,55 | Peor borde con malla 0,7 | Ancho a −10 dB | Placa |
|---|---|---|---|---|
| Iteración 0 (recta) | −11,1 dB | **−5,0 dB** (resuena a 2350 MHz) | 131–142 MHz | 7 × 74 mm |
| Iteración 1 | −10,8 dB | **−6,4 dB** (2369 MHz) | 101–134 MHz | 22 × 82 mm |
| Iteración 2 | −12,4 dB | −10,7 dB (2405 MHz) | 153–198 MHz | 22 × 88 mm |
| Iteración 3 | −10,6 dB | −12,3 dB (2443 MHz) | 127–147 MHz | 16 × 56 mm |

El cable cuesta 1–2 dB en el borde y mueve la resonancia 10–25 MHz. **Recomendación (solo simulación)**: iteración 3 para una placa compacta y robusta a la malla; iteración 2 si importa la banda ancha. La recta y la iteración 1 pierden la banda con la malla de 0,7 mm: no se sabe si es sensibilidad numérica o física, no fabricarlas antes de aclararlo. Las medidas de la J-pole enviada (antirresonancias a 1236 y 2185 MHz) siguen sin explicar.

**Por qué la recta y la iteración 1 «pierden la banda» con malla gruesa (30-11, `salidas/_barridos/MALLA_it0_it1.json`)**: con pasos de 0,2 a 0,9 mm la resonancia **baja de forma sistemática al engrosar la malla**, no solo con 0,7 mm. Recta: 2409 / 2450 MHz con 0,2 / 0,25 mm (peor borde −9,2 / −13,0 dB) y 2337–2392 MHz con 0,5–0,9 (−4,6 a −8,3 dB); iteración 1: 2449 / 2441 MHz con 0,2 / 0,25 mm (−11,3 / −12,7 dB) y 2338–2403 con 0,5–0,9 (−5,6 a −9,4 dB). Es el efecto de malla conocido (lección 4: la resonancia sale ~2 % baja con malla gruesa), más fuerte en estas dos por sus tiras estrechas con hueco ancho. Con la malla fina las dos caen en la banda, así que la verificación con 0,7 mm era demasiado exigente; la recta sigue dando algo menos de −10 dB en el peor borde y la iteración 1 es la mejor de las dos. **Referencia a usar: malla ≤ 0,25 mm** (más lenta).

**Cotas para hacerla a mano** (30-11; las del generador, `tipos.generar`, a 2441,75 MHz; todo en mm). Hay que hacerla **sobre FR4 de 1,6 mm** (cobre de una placa en blanco o cinta de cobre sobre FR4): está simulada con el sustrato y en el aire resonaría más alta. Chirptenna Wire no sirve para esto (su J-pole de varilla no genera a 2,4 GHz: PyNEC falla con la separación mínima de 12 mm).

| Diseño | Placa | Radiador | Adaptador | Altura de la toma | Pista / hueco | Traza total |
|---|---|---|---|---|---|---|
| Iteración 3 (Koch) | 21,2 × 58,8 | 17,2 × 54,8 | 20,4 | 2,76 | 1,705 / 3,271 | 79,4 |
| Iteración 2 (Koch) | 27,6 × 90,5 | 23,6 × 86,5 | 31,5 | 11,99 | 2,007 / 2,994 | 96,0 |
| Recta | 13,8 × 76,8 | 9,8 × 72,8 | 21,7 | 5,23 | 1,31 / 7,176 | 50,4 |

La recta es la única fácil de cortar a mano (dos tiras rectas de 1,3 mm separadas 7,2 mm); las de Koch necesitan el dibujo del generador (`diseno.json` + exportación a DXF/Gerber para fresar o grabar). La recta además pierde la banda con malla de 0,7 mm en la simulación (ver arriba).

Las dos resuenan **por encima** de lo simulado con εr 4,5. Simulado en 3D con la geometría impresa (tanδ 0,02, `herramientas/sensibilidad_er.py`, `salidas/_barridos/SENS_er_medida`, centro de banda a −10 dB):

| εr | Yagi (MHz) | Sierpinski (MHz) |
|---|---|---|
| 3,9 | **2537,8** (banda 2450–2629) | 2532,9 |
| 4,2 | 2489,9 | **2501,1** |
| 4,5 | 2446,9 | 2475,5 |
| 4,9 | 2394,2 | 2446,2 |
| medido | 2534 (banda 2489–2577) | 2502 (banda desde 2274) |

**Matiz posterior (ruido de malla)**: con el paso de malla ×0,85 y ×1,15 (εr 4,5) el Sierpinski da 2487 y 2479 MHz (estable) pero la Yagi cae a 2379 y 2364 MHz (−3 %): la simulación de la Yagi no es fiable a mejor de ~3 %, así que su «εr 3,9» no se sostiene; el Sierpinski sí (εr ≈ 4,2–4,4). Con εr 4,9 ambas quedan peor que con 4,5. El grosor (1,45–1,6 mm) mueve menos del 1,5 %.

**Convergencia de la Yagi (εr 4,5, paso de malla 0,617 → 0,295 mm)**: 2364, 2447, 2379, 2404, 2421 MHz (no monótona con la malla gruesa; con las dos mallas más finas sube despacio, 2404 y 2421 MHz, banda −10 dB 2355–2489 MHz con la más fina). El valor convergido a εr 4,5 es ≈ 2420–2440 MHz, así que la medida (2534 MHz, banda 2489–2577) queda un ~4 % por encima y haría falta εr ≈ 3,7: no es creíble para FR4. La causa debe de estar en la medida (cable sin ferrita, SMA, corrientes en el cable) o en algo de la antena no modelado. Pendiente: medirla con y sin ferrita. La banda de la Yagi medida (88 MHz) es la mitad de la simulada (179 MHz con εr 3,9) y su mínimo, menos profundo (−12,1 frente a −17,6 dB): eso no lo explica la εr.

El meandro y el panel 2×2 estaban preparados en `pedido_2G4/` pero **no se pidieron**. Los diseños **bibanda** y los de 868 MHz de la
campaña de GPU tampoco. (La J-pole unida y la IFA bibanda quedaron descartadas como siguiente pedido: no aguantan el cambio de malla, ver `bibanda_robustez.md`.)

## Guion de medida con el NanoVNA

Reglas de `CLAUDE.md` (obligatorias): nunca enviar `save` al equipo, restaurar el barrido y el estado de calibración al terminar, y medir
con el usuario delante (hay que cambiar estándares y conexiones a mano).

1. **Calibración.** `python vna\calibrar_pc.py verificar completa_50k_2700M` (50 kHz–2,7 GHz, OSL + THRU) con la carga puesta. Si falla,
   recalibrar con `calibrar_pc.py` (un paso por ejecución).
2. **Cupones primero (dan la εr).** Medir la resonancia de cada anillo (cupón A: 868 MHz y 2,4 GHz; cupón B: 5,8 GHz) y las líneas
   abiertas y en L (`vna\medir_linea.py`, `vna\medir_antena_pc.py`). Con la frecuencia medida de cada anillo, `cupon/simular_anillo.py
   <anillo>` da la εr que la reproduce (la caché es por radio; probar εr de 4,0 a 4,8). Anotar también tanδ si hay pérdida visible.
3. **Antenas.** Una por una, soldando el SMA con cuidado (que el vivo y la masa queden como en el render del diseño) y con una ferrita en
   el cable (las antenas con masa pequeña usan el cable como parte de la antena). `python vna\medir_antena_pc.py <nombre>
   completa_50k_2700M --zoom 2000 3000` guarda el `.s1p`, el `.json` (bandas a −10 dB) y el `.png`. Medir lejos de objetos metálicos y
   de la mano; repetir con la antena girada 90° para ver cuánto influye el cable.
4. **Comparar.** `python vna\comparar.py comparacion.png simulado.s1p medido.s1p --banda 2400 2483.5` y rellenar una tabla: resonancia
   simulada y medida, desplazamiento en %, S11 en 2441,75 MHz y banda a −10 dB. Si todas se desplazan en el mismo sentido y porcentaje, la
   causa es la εr (no la geometría): `python herramientas/sensibilidad_er.py` da la resonancia simulada con εr de 4,2, 4,5 y 4,8 para
   comparar. Una regla aproximada para una microstrip o un parche: Δf/f ≈ −½·q·Δεr/εr con q ≈ 0,6–1.
5. **Ajustar.** Las que lo permiten (monopolo de Koch con marcas) se recortan por las marcas hasta 2441,75 MHz; la pestaña «Medir» de la
   interfaz lo guía y compara con la medida anterior.
6. **Volver al generador.** Cuando la εr esté cerrada, cambiar el sustrato en `antenas/materiales.py` (hoy 4,5; los cupones dan 4,2–4,55
   contra la simulación 3D y 4,9–5,0 con fórmulas), regenerar `antenas/calibracion_estimaciones.json` (`herramientas/calibrar_estimaciones.py`) y volver a simular lo que importe.

## Sensibilidad a la εr (simulada)

`herramientas/sensibilidad_er.py` simula cada diseño pedido con la geometría impresa y εr 4,2, 4,5 y 4,8. Resultados en
`salidas/_barridos/SENS_er_pedido/`, resumidos en [`medidas/predicciones_2G4.md`](medidas/predicciones_2G4.md).
