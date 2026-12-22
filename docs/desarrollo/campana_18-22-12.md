# Campaña del 13 al 22-12-2026: parches y antenas impresas en FR4 y PTFE

Solo simulación (openEMS en GPU). Búsquedas bayesianas de `herramientas/barrido.py --modo bayes`, casi todas a 2,4 GHz, para saber qué tipos
ganan algo al pasar de FR4 a PTFE (ZYF265D de 1,52 mm: εr 2,65, tanδ 0,0019). Los datos completos están en `salidas/_barridos/RF*` (local, fuera del
repositorio). Nada de esto está fabricado ni medido. El 22-12 el usuario paró la cola y se hizo balance.

## Conclusiones

1. **El PTFE arregla la eficiencia de los parches, no su banda.** La η pasa de ~50 % a ~90 % y la ganancia de ~3 a ~7 dBi, pero con 1,52 mm de grosor
   ningún parche suelto llega a −10 dB en los 83,5 MHz de la banda ISM. El que más se acerca es el de parásito por el borde (`parche_gap`, −8 dB en el peor punto).
2. **En los tipos que ya radian por el aire (dipolos, IFA, PIFA, LPDA, Yagi) el PTFE aporta poco**: la η sube de ~85–95 % a ~100 % (menos de 1 dB) y el
   tamaño crece. No compensa su precio salvo en arrays y en 5,8 GHz.
3. **En los arrays sí se nota**: el superdirectivo de 4 dipolos con reflector pasa de 7,4–8,6 dBi (η 61 %) a 11,6–12,4 dBi (η 96–97 %), y el array en serie, de 6,4 dBi
   (η 32 %) a 9,8 dBi (η 90 %).
4. **El PTFE no salva a los que no adaptan**: parche en U, λ/4 con vías, Minkowski, ranura anular, SIW y el parche con ranura siguen sin adaptar.
5. **Una sola malla no basta.** Entre pasos de malla el peor S11 cambia de 2 a 8 dB. Solo están comprobados con varias mallas los diseños de la segunda tabla.

## Cómo leer las tablas

- «Peor S11» es el máximo en la ventana de la banda (83,5 MHz a 2,4 GHz; 7 MHz a 868 MHz y 150 MHz a 5,8 GHz). Cada fila es el mejor punto de su barrido
  según ese valor.
- «Banda −10 dB» es la banda que contiene el mínimo más cercano que encuentra el programa; en antenas con varias resonancias puede no ser la de uso.
- G es la **ganancia** (con pérdidas), no la directividad. La GPU da la η y la ganancia algo altas (hasta un 2 % por encima del 100 %).

## Mejor punto de cada barrido

| Barrido | Tipo | Sustrato | f (MHz) | Puntos | Malla (mm) | Peor S11 en la banda (dB) | S11 en el centro (dB) | Banda −10 dB (MHz) | G (dBi) | η (%) | Máximo del haz |
|---|---|---|---|---|---|---|---|---|---|---|---|
| RF10_gap_ptfe_bayes | `parche_gap` | PTFE 1,52 mm | 2441,75 | 15 | 0,15 | −8,0 | −15,5 | 2409–2481 | 7,8 | 93 | θ 15°, φ 90° |
| RF11v_gap_ptfe_0.13 | `parche_gap` | PTFE 1,52 mm | 2441,75 | 1 | 0,13 | −8,3 | −11,4 | 2404–2453 | 7,7 | 93 | θ 15°, φ 90° |
| RF11v_gap_ptfe_0.18 | `parche_gap` | PTFE 1,52 mm | 2441,75 | 1 | 0,18 | −7,5 | −12,3 | 2414–2456 | 7,8 | 94 | θ 15°, φ 90° |
| RF12_corto_ptfe_bayes | `parche_corto` | PTFE 1,52 mm | 2441,75 | 30 | 1,08 | −2,0 | −2,3 | — | 4,0 | 89 | θ 6°, φ 276° |
| RF13_minkowski_ptfe_bayes | `parche_minkowski` | PTFE 1,52 mm | 2441,75 | 30 | 0,36 | −2,5 | −3,1 | — | 6,1 | 84 | θ 0°, φ 132° |
| RF14_minkowski_ptfe_bayes2 | `parche_minkowski` | PTFE 1,52 mm | 2441,75 | 30 | 0,36 | −3,4 | −4,2 | — | 6,5 | 90 | θ 0°, φ 132° |
| RF15_parche_u_ptfe_bayes | `parche_u` | PTFE 1,52 mm | 2441,75 | 39 | 0,22 | −4,6 | −6,7 | — | 6,5 | 90 | θ 0°, φ 12° |
| RF16_parche_u_ptfe_bayes2 | `parche_u` | PTFE 1,52 mm | 2441,75 | 30 | 0,93 | −4,8 | −8,1 | — | 6,5 | 92 | θ 0°, φ 204° |
| RF17_parche_u_ptfe_bayes3 | `parche_u` | PTFE 1,52 mm | 2441,75 | 30 | 0,74 | −4,0 | −5,0 | — | 6,7 | 93 | θ 0°, φ 12° |
| RF18_quasi_yagi_ptfe_bayes | `yagi_koch` | PTFE 1,52 mm | 2441,75 | 28 | 0,15 | −11,5 | −16,2 | — | 7,7 | 97 | θ 87°, φ 90° |
| RF19_parche_e_ptfe | `parche_e` | PTFE 1,52 mm | 2441,75 | 50 | 0,38 | −7,5 | −16,3 | 2424–2473 | 7,0 | 94 | θ 0°, φ 312° |
| RF20_casi_cuadrado_ptfe | `parche_casi_cuadrado` | PTFE 1,52 mm | 2441,75 | 42 | 1,08 | −6,4 | −10,4 | 2403–2442 | 6,2 | 86 | θ 0°, φ 6° |
| RF21_cp_truncado_ptfe | `parche_cp_truncado` | PTFE 1,52 mm | 2441,75 | 24 | 1,08 | −1,5 | −3,4 | 2313–2399 | 6,5 | 90 | θ 0°, φ 48° |
| RF22_ranura_anular_ptfe | `ranura_anular` | PTFE 1,52 mm | 2441,75 | 24 | 0,49 | −5,0 | −5,2 | — | 4,2 | 101 | θ 9°, φ 270° |
| RF23_triangular_ptfe | `parche_triangular` | PTFE 1,52 mm | 2441,75 | 18 | 1,08 | −2,0 | −5,3 | 2399–2412 | 6,2 | 93 | θ 0°, φ 72° |
| RF24_disco_ptfe | `parche_disco` | PTFE 1,52 mm | 2441,75 | 18 | 1,08 | −4,9 | −7,2 | — | 6,5 | 90 | θ 0°, φ 60° |
| RF25_rect_muesca_ptfe | `parche_rectangular` | PTFE 1,52 mm | 2441,75 | 20 | 0,36 | −4,8 | −8,6 | — | 7,1 | 92 | θ 0°, φ 12° |
| RF26_triangular_fr4 | `parche_triangular` | FR4 1,6 mm | 2441,75 | 18 | 1,08 | −5,6 | −13,7 | 2419–2458 | 2,7 | 48 | θ 3°, φ 270° |
| RF27_disco_fr4 | `parche_disco` | FR4 1,6 mm | 2441,75 | 18 | 1,08 | −7,9 | −12,1 | 2417–2469 | 3,3 | 51 | θ 0°, φ 120° |
| RF28_cp_truncado_fr4 | `parche_cp_truncado` | FR4 1,6 mm | 2441,75 | 24 | 1,08 | −2,7 | −6,2 | 2383–2414 | 3,3 | 52 | θ 0°, φ 330° |
| RF29_monopolo_bibanda_fr4 | `monopolo_bibanda` | FR4 1,6 mm | 2441,75 | 30 | 0,39 | −12,7 | −13,7 | 2342–2549 | 2,1 | 91 | θ 177°, φ 198° |
| RF30_array_parches_ptfe | `array_parches` | PTFE 1,52 mm | 2441,75 | 1 | 0,21 | −0,1 | −2,4 | 2401–2421 | 6,7 | 48 | θ 33°, φ 270° |
| RF32_parche_ranura_ptfe | `parche_ranura` | PTFE 1,52 mm | 2441,75 | 24 | 0,52 | −1,5 | −9,7 | — | 6,4 | 83 | θ 12°, φ 264° |
| RF33_parche_apilado_ptfe | `parche_apilado` | PTFE 1,52 mm | 2441,75 | 24 | 0,52 | −4,3 | −19,2 | 2425–2465 | 7,3 | 92 | θ 6°, φ 90° |
| RF34_ifa_ptfe | `ifa` | PTFE 1,52 mm | 2441,75 | 20 | 0,32 | −19,0 | −28,8 | 2277–2622 | 2,8 | 99 | θ 150°, φ 354° |
| RF35_mifa_ptfe | `mifa` | PTFE 1,52 mm | 2441,75 | 20 | 0,18 | −3,0 | −3,2 | — | 3,7 | 99 | θ 159°, φ 342° |
| RF36_quasi_yagi_fr4_centrada | `yagi_koch` | FR4 1,6 mm | 2441,75 | 22 | 0,15 | −9,7 | −17,2 | 2403–2484 | 6,8 | 68 | θ 87°, φ 90° |
| RF37_parche_corto_ptfe | `parche_corto` | PTFE 1,52 mm | 2441,75 | 20 | 1,08 | −2,7 | −3,6 | — | 4,2 | 90 | θ 6°, φ 276° |
| RF38_parche_sonda_ptfe | `parche_sonda` | PTFE 1,52 mm | 2441,75 | 18 | 1,08 | −2,6 | −5,8 | 2471–2497 | 7,2 | 95 | θ 0°, φ 72° |
| RF39_array_serie_ptfe | `array_serie` | PTFE 1,52 mm | 2441,75 | 1 | 0,13 | −0,2 | −1,7 | 2001–2017 | 0,6 | 10 | θ 18°, φ 90° |
| RF40_moxon_ptfe | `moxon` | PTFE 1,52 mm | 2441,75 | 28 | 0,29 | −4,3 | −4,7 | — | 4,2 | 99 | θ 84°, φ 90° |
| RF41_moxon_fr4 | `moxon` | FR4 1,6 mm | 2441,75 | 45 | 0,29 | −8,4 | −8,9 | 2004–2170 | 3,2 | 90 | θ 87°, φ 90° |
| RF42_ila_ptfe | `ila` | PTFE 1,52 mm | 2441,75 | 36 | 0,34 | −7,4 | −7,9 | — | 2,2 | 98 | θ 159°, φ 348° |
| RF43_bigotes_ptfe | `dipolo_bigotes` | PTFE 1,52 mm | 2441,75 | 24 | 0,54 | −24,4 | −42,8 | 2219–2771 | 2,5 | 101 | θ 177°, φ 150° |
| RF44_ranura_fr4 | `parche_ranura` | FR4 1,6 mm | 2441,75 | 12 | 0,25 | −0,6 | −0,6 | 2709–2756 | −5,6 | 7 | θ 27°, φ 270° |
| RF45_ranura_ptfe | `antena_ranura` | PTFE 1,52 mm | 2441,75 | 24 | 0,49 | −3,7 | −4,3 | 2662–2989 | 5,1 | 98 | θ 177°, φ 222° |
| RF46_plegado_ptfe | `dipolo_plegado` | PTFE 1,52 mm | 2441,75 | 32 | 0,17 | −9,2 | −10,1 | 2435–2508 | 2,2 | 100 | θ 177°, φ 222° |
| RF47_plegado_fr4 | `dipolo_plegado` | FR4 1,6 mm | 2441,75 | 16 | 0,14 | −7,5 | −7,9 | — | 1,4 | 88 | θ 105°, φ 324° |
| RF48_lpda_ptfe | `lpda` | PTFE 1,52 mm | 2441,75 | 24 | 0,54 | −27,0 | −31,1 | 2237–2635 | 7,5 | 101 | θ 90°, φ 276° |
| RF49_yagi_boom_ptfe | `yagi_boom` | PTFE 1,52 mm | 2441,75 | 28 | 0,54 | −18,7 | −35,2 | 2325–2572 | 5,8 | 100 | θ 90°, φ 90° |
| RF50_torniquete_ptfe | `torniquete` | PTFE 1,52 mm | 2441,75 | 20 | 0,36 | −23,6 | −42,5 | 2064–2686 | 2,3 | 100 | θ 6°, φ 222° |
| RF51_superdir_ptfe | `superdirectiva` | PTFE 1,52 mm | 2441,75 | 24 | 0,29 | −17,6 | −26,8 | 2326–2552 | 4,5 | 100 | θ 90°, φ 90° |
| RF52_huygens_ptfe | `huygens_planar` | PTFE 1,52 mm | 2441,75 | 20 | 0,29 | −17,5 | −20,6 | 2303–2595 | 3,4 | 99 | θ 90°, φ 90° |
| RF53_siw_ptfe | `antena_siw` | PTFE 1,52 mm | 2441,75 | 19 | 0,42 | −2,1 | −2,1 | 2518–2530 | 7,7 | 78 | θ 18°, φ 66° |
| RF54_circular_ptfe | `parche_circular` | PTFE 1,52 mm | 2441,75 | 19 | 0,52 | −3,7 | −13,5 | 2432–2461 | 6,7 | 91 | θ 9°, φ 270° |
| RF55_ifa_fr4 | `ifa` | FR4 1,6 mm | 2441,75 | 20 | 0,32 | −14,5 | −16,2 | 2299–2590 | 2,5 | 92 | θ 156°, φ 354° |
| RF56_pifa_ptfe | `pifa` | PTFE 1,52 mm | 2441,75 | 20 | 0,32 | −17,3 | −26,4 | 2336–2570 | 2,5 | 98 | θ 156°, φ 354° |
| RF57_mifa_fr4 | `mifa` | FR4 1,6 mm | 2441,75 | 20 | 0,18 | −14,8 | −15,6 | 2255–2733 | 2,4 | 88 | θ 159°, φ 336° |
| RF58_bibanda_ptfe | `monopolo_bibanda` | PTFE 1,52 mm | 2441,75 | 30 | 0,39 | −10,3 | −10,8 | 2388–2513 | 2,5 | 98 | θ 177°, φ 342° |
| RF59_ifa_ptfe_paso04 | `ifa` | PTFE 1,52 mm | 2441,75 | 16 | 0,40 | −16,9 | −21,0 | 2281–2608 | 3,0 | 101 | θ 159°, φ 348° |
| RF60_bigotes_fr4 | `dipolo_bigotes` | FR4 1,6 mm | 2441,75 | 24 | 0,71 | −23,0 | −28,1 | 2207–2785 | 2,1 | 94 | θ 177°, φ 126° |
| RF61_bigotes_868_ptfe | `dipolo_bigotes` | PTFE 1,52 mm | 866,5 | 24 | 1,08 | −30,0 | −32,2 | 797–980 | 2,0 | 100 | θ 174°, φ 246° |
| RF62b_plegado_868_ptfe | `dipolo_plegado` | PTFE 1,52 mm | 866,5 | 6 | 0,30 | −12,4 | −12,6 | 846–885 | 2,0 | 101 | θ 156°, φ 318° |
| RF63_ifa_868_ptfe | `ifa` | PTFE 1,52 mm | 866,5 | 20 | 0,35 | −11,4 | −11,5 | 853–883 | 2,5 | 102 | θ 153°, φ 354° |
| RF64_bigotes_58_ptfe | `dipolo_bigotes` | PTFE 1,52 mm | 5800 | 17 | 0,23 | −18,8 | −19,6 | 5027–7161 | 2,9 | 97 | θ 171°, φ 144° |
| RF65_ifa_58_ptfe | `ifa` | PTFE 1,52 mm | 5800 | 20 | 0,21 | −9,4 | −9,7 | — | 3,5 | 97 | θ 168°, φ 342° |
| RF66_bowtie_ptfe | `dipolo_bowtie` | PTFE 1,52 mm | 2441,75 | 20 | 0,42 | −20,0 | −21,6 | 2220–2761 | 2,0 | 99 | θ 177°, φ 240° |

`RF10`, `RF30`, `RF39`, `RF53`, `RF62b` y `RF64` se cortaron antes de acabar. `RF62` falló al arrancar (cero puntos) y lo sustituye `RF62b`.
`RF30` (array de parches en PTFE) solo tiene un punto, sin centrar: no dice nada del tipo.

## Verificación con otras mallas

| Diseño | Malla (mm) | Peor S11 (dB) | S11 en el centro (dB) | Banda −10 dB (MHz) | G (dBi) |
|---|---|---|---|---|---|
| RF29_bibanda_fr4 | 0,30 | −11,7 | −13,1 | 2362–2564 | 2,4 |
| RF29_bibanda_fr4 | 0,47 | −9,6 | −10,9 | 2412–2577 | 2,1 |
| RF29_bibanda_fr4 | 0,55 | −11,6 | −13,5 | 2313–2515 | 2,5 |
| RF34_ifa_ptfe | 0,24 | −15,5 | −20,7 | 2250–2585 | 2,8 |
| RF34_ifa_ptfe | 0,40 | −15,6 | −21,0 | 2256–2585 | 2,7 |
| RF34_ifa_ptfe | 0,50 | −9,2 | −11,0 | 2185–2461 | 3,1 |
| RF43_bigotes | 0,40 | −19,6 | −25,5 | 2245–2828 | 2,4 |
| RF43_bigotes | 0,47 | −21,6 | −29,9 | 2233–2782 | 2,4 |
| RF43_bigotes | 0,62 | −21,9 | −28,8 | 2204–2727 | 2,5 |
| RF43_bigotes | 0,75 | −24,8 | −38,2 | 2215–2754 | 2,4 |
| RF46_plegado | 0,13 | −8,3 | −9,0 | — | 2,1 |
| RF46_plegado | 0,21 | −7,9 | −8,6 | — | 2,1 |
| RF48_lpda | 0,40 | −20,7 | −22,6 | 2082–2110 | 7,0 |
| RF48_lpda | 0,68 | −16,8 | −18,9 | 2067–2098 | 6,9 |
| RF49_yagi_boom | 0,40 | −15,3 | −23,6 | 2346–2605 | 5,5 |
| RF49_yagi_boom | 0,68 | −15,1 | −22,5 | 2300–2551 | 5,1 |
| RF50_torniquete | 0,28 | −18,6 | −24,7 | 2030–2645 | 2,1 |
| RF50_torniquete | 0,45 | −16,2 | −19,9 | 2115–2621 | 2,2 |
| RF51_superdirectiva | 0,22 | −13,8 | −20,8 | 2295–2526 | 4,2 |
| RF51_superdirectiva | 0,36 | −10,0 | −14,2 | 2269–2484 | 4,7 |
| RF52_huygens_planar | 0,22 | −14,6 | −18,8 | 2272–2559 | 3,4 |
| RF52_huygens_planar | 0,36 | −12,4 | −16,0 | 2253–2526 | 3,5 |

El parche con parásito en PTFE se verificó aparte (`RF11v`, en la primera tabla) y el dipolo plegado y el monopolo de dos tiras no llegan a −10 dB en todas
las mallas. La IFA pierde la banda con la malla más gruesa (0,50 mm).

**Sin verificar con otra malla**: `RF55` a `RF58`, `RF60`, `RF61`, `RF62b` y `RF63` a `RF66` (IFA en FR4, a 868 MHz y a 5,8 GHz; PIFA y MIFA; bigotes en FR4, a 868 MHz
y a 5,8 GHz; dipolo plegado a 868 MHz; bowtie en PTFE), el array en serie en PTFE, la antena de ranura optimizada y la quasi-Yagi recta (en FR4 y en PTFE).

## Otros resultados de estos días que conviene no perder

| Tipo | Barrido | Peor S11 | Ganancia y η | Nota |
|---|---|---|---|---|
| Antena de ranura, FR4 | `OPT_ranura` (54 puntos) | −24,7 dB | 4,8 dBi, 73 % | ranura 79,8 × 3,72 mm, stub 12,7, desplazamiento 2,28; una malla; no son los valores por defecto |
| Moxon, FR4 | `OPT_moxon2` (40) | −20,5 dB | 5,6 dBi en la verificación con tres mallas (−16,9 dB) | alimentación frontal; no son los valores por defecto (−3,6 dB) |
| Array en serie, FR4 | `OPT_array_serie` (45) | −15,8 dB | 6,4 dBi, 32 % | la pérdida del FR4 se come la ganancia |
| Array en serie, PTFE 1,65 mm | `OPT_array_serie_ptfe` (41) | −10,5 dB | 9,8 dBi, 90 % | haz a 24°; una malla |
| Reflector de esquina, 90° | `reflector_cal` (1) | −14,1 dB | 11,0 dBi, 95 % | una simulación |
| Guía SIW, FR4 | `FUNC_siw` (12) | −16,9 dB | 0,7 dBi, 12 % | adapta porque se come la potencia |

## Diseños que han pasado al programa

Siete diseños en PTFE ZYF265D de 1,52 mm a 2,4 GHz, todos con varias mallas, están en `tipos.DISENOS_SIMULADOS` y salen al elegir ese sustrato y esa banda: IFA,
dipolo de bigotes, log-periódica, Yagi con boom (recta, un director), torniquete (adapta, pero **no** es circular), superdirectiva y fuente de Huygens. El generador da exactamente la
geometría simulada y su placa pasa el DRC de KiCad.

Al comprobarlo salió un fallo de exportación: con PTFE de 1,52 y 1,65 mm la línea de 50 Ω pasa de 4 mm y quedaba a 0,07 mm de los pads de masa del SMA (o los pisaba).
Desde el 22-12 el exportador estrecha la línea a 3,9 mm en los ~5 mm del conector. Ese tramo no está en la simulación.

## Qué queda si se retoma

- `RF62b` está en la cola y hay 14 trabajos aparcados (array de parches y panel en PTFE, por tramos).
- Antes de añadir más barridos: verificar mallas de la lista de arriba y, sobre todo, fabricar y medir. Ninguna conclusión de esta campaña tiene una placa detrás.

## Correcciones a lo publicado en la 0.7.0

- Las cifras en dBi de los tipos de RFLab y de las superdirectivas eran **directividades**. La ganancia real de los parches en FR4 es unos 3 dB menor (por ejemplo, el parche con
  sonda: 6,3 dBi de directividad, 3,5 dBi de ganancia).
- El parche en E, el de parásito y el casi cuadrado se optimizaron con una ventana de 20 MHz, no con los 83,5 MHz de la ISM: «adapta» quería decir en el centro. Con la banda entera, el casi
  cuadrado sí la cubre en FR4; los otros dos, no.
