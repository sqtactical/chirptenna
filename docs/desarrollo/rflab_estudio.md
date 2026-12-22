# Estudio del generador de RFLab (09-12)

> **Correcciones (22-12).** (1) La columna «D / η» de los resultados es **directividad**: la ganancia real es D + 10·log10(η), unos 3 dB menos en FR4 (sonda 3,5 dBi, disco 2,9, CP truncado
> 3,4, triangular 2,5, E 3,8). (2) El parche en E, el de parásito y el casi cuadrado se optimizaron después (`RF5`) con una ventana de 20 MHz, no con los 83,5 MHz de la ISM.
> (3) «Adapta» significa aquí que hay banda a −10 dB, no que cubra la ISM. El estado vigente de cada tipo está en [`docs/ESTADO_REAL.md`](../ESTADO_REAL.md) y la campaña posterior,
> con PTFE, en [`campana_18-22-12.md`](campana_18-22-12.md).

Fuente: https://rfstudiolabs.com/antennas/antenna-designer.html (33 diseños; SVG, DXF y Gerber; sin simulación; «All rights reserved»).
Se usó como una caja negra: se pidió cada diseño a 2440 MHz, FR4 εr 4,4, h 1,6 mm, Z0 50 Ω, y se anotaron las **cotas que da** (hechos numéricos) y las **fórmulas que cita** (de libro).
No se copió su código (no tiene licencia); lo que sigue se reescribiría desde la bibliografía y se validaría con openEMS.
Revisión del código del navegador: sin rastro de Chirptenna (JS propio, sin fractales ni nombres nuestros).

## Idea central: alimentación directa (sonda coaxial)

RFLab alimenta casi todos los parches **con sonda a través del plano de masa** (o por inset), no con línea y transformador por el borde.
Nuestros parches que no van (`parche_circular`, `parche_cp`, `parche_ranura`, `parche_apilado`) llevan todos **línea microstrip por el borde**: la línea radia, carga el parche y en FR4 pierde.
Hipótesis a probar: con sonda (puerto `pasante` en `(x, y)` dentro del parche, ya existe para el panel, la espiral y el torniquete) varios de ellos adaptan y la polarización circular aparece.
Límite honesto: la mejora de ancho de banda del U-slot y del E (15–30 % según ellos) vale con sustrato grueso (h ≳ 0,05 λ); a 2,4 GHz con 1,6 mm (0,013 λ0) hay que esperar poco. La eficiencia del FR4 (η ~47 % en parches) no cambia.

## Comparación con nuestro catálogo

| RFLab | Nuestro tipo | Estado nuestro | Qué aprender |
|---|---|---|---|
| Parche rectangular (inset, λ/4, sonda) | `parche_rectangular` | validada | Añadir **sonda**. Su inset: 10,73 mm, W 37,39, L 28,93, Rin 321 Ω, BW 1,1 % |
| Parche circular (sonda o inset) | `parche_circular` es casi cuadrado con esquinas cortadas | no funciona | Circular de verdad: a = 16,67 mm, ae = 17,19 (TM11), sonda a ρ0 = 5,69 mm (Rin supuesta 150–300 Ω) |
| CP con esquinas truncadas | `parche_circular` | no funciona | Lado a = 29,17 mm, corte c = a/√(2·Q0), Q0 = c0·√εe/(4·f·h) = 38,5 → c = 3,32 mm; **sonda en la diagonal**, 11,65 mm del borde |
| CP casi cuadrado | no existe | — | Lados a(1 ± 1/(2·Q0)): 29,55 × 28,79 mm; **sonda en la diagonal a 12,53 mm de los dos bordes** (cada modo aporta Z0/2). Es la forma más simple de CP |
| U-slot (sonda) | `parche_ranura` | no funciona | Ranura Ls = k·λ0/(2√εe), εe = (εr+1)/2; B = 16,8 mm, brazos Lu 11,8 mm, hueco entre brazos 13,8 mm, base a 7,2 mm del borde; **sonda dentro de la U** a 10,7 mm |
| E-shaped | no existe | — | Dos ranuras paralelas de 13,7 mm a ±7,5 mm del eje, ancho 1,5 mm; patch un poco más corto (27,5 mm) |
| Parche con parásito por gap | `parche_apilado` (parásito acoplado) | no funciona | Parásito del mismo ancho, Lp = 1,04·L (30,09 mm), gap 1 mm, alimentado por inset en el activo (nosotros lo alimentábamos peor) |
| Triangular equilátero | no existe | — | a = 38,29 mm (fr = 2c/(3·ae·√εr), ae = a + h/√εr); sonda en el eje a 10,94 mm de la base; área 45 % de un cuadrado |
| Parche λ/4 con vías en un borde | no existe | — | Mitad del tamaño: 37,39 × 14,76 mm, 15 vías Ø 0,3 mm cada 2,6 mm, sonda a 12,4 mm del borde abierto; ganancia 3–5 dBi |
| Array 1×N corporativo (2, 4, 8) | `array_parches` | pendiente | Patch con inset a 2·Z0, línea 2·Z0 (0,661 mm) y transformador λ/4 de √2·Z0 (1,57 mm) en cada T |
| Array 2×2 centrado | `array_parches` | pendiente | Fila superior espejada y λg/2 extra de línea (35,1 mm) para compensar el signo |
| Array serie resonante 1×N | `array_serie` | pendiente | Paso λg, enlaces de 100 Ω (0,661 mm) |
| Dipolo (paralelo o microstrip + brazo inferior) | `dipolo` | validada | L = k·λ0/(2√εe) con εe = (εr+1)/2: 35,52 mm a 2440 MHz (k = 1, sin trimar) |
| Bowtie | `dipolo_bowtie` | validada | Flare 60°: L 37,39 mm |
| Monopolo λ/4 | `monopolo_recto` | validada | Lm 17,76 mm, masa 36,9 × 18,4 mm |
| **Monopolo CPW uniplanar** | `uwb_cpw` (sin simular: falta el puerto coplanar) | pendiente | Monopolo 6 × 15,8 mm, gap 0,365 mm, tira central 3 mm, masa a cada lado, dg = 1 mm; BW 20–60 %. Resuelve el puerto que nos falta si se simula con el gap |
| Dipolo plegado | `dipolo_plegado` | validada | — |
| **Monopolo bibanda de dos tiras** | `multibanda` bibanda no robusta | no robusta | L1 17,76 y L2 8,07 mm (razón 2,2) unidos por una barra, tiras de 1,5 mm separadas 3 mm. Más simple que nuestra J-pole/IFA bibanda; probar |
| Meandro | `monopolo_meandro` | validada | — |
| IFA / PIFA | `ifa`, `pifa` | validadas | PIFA: placa 11,8 × 7,4 mm, corto 3 mm con 2 vías, alimentación a 4,5 mm del corto, εe 3,6 |
| **ILA** (L invertida) | no existe | — | Variante de la IFA sin corto, R 15–30 Ω; trivial |
| **MIFA** | no existe | — | IFA con la rama en meandro: H 3 mm, amplitud 2,5 mm, 3 pasadas, 7,5 × 5,9 mm de huella |
| Ranura alimentada por microstrip | `antena_ranura` | pendiente | Ranura 37,4 × 2 mm, stub λg/4 (16,66 mm), alimentación a 5,6 mm del centro |
| **Ranura anular** | no existe | — | Circunferencia media = λ0/√εe (74,8 mm), radio medio 11,9 mm, ancho 2 mm, stub λg/4 |
| Yagi | `yagi_boom` | validada | Fórmulas de proporciones clásicas escaladas con λe = λ0/√εe |
| LPDA (Carrel) | `lpda` | validada | τ 0,9, σ 0,12, 12 elementos; Bar = 1,1 + 7,7(1−τ)² cot α |
| Quasi-Yagi | `yagi_koch` (de Koch) | no funciona | Con dipolo recto y directores acortados funciona; nuestra versión recta ya existe en `yagi_boom` |
| Lazo | `bucle` | pendiente | Lazo resonante de circunferencia 0,95·λ0/√εe (71 mm), R 100–130 Ω |
| Espiral | `espiral` | pendiente | R 11,9 mm, 2,5 vueltas, para 2,44–7,32 GHz; la nuestra va a 27,7 mm con una bobina |
| Disco / elipse UWB | `monopolo_uwb` | pendiente | 2b + gap = 72/(f·√εe) (Ammann y Chen) |
| Vivaldi antipodal | `vivaldi` | validada | Perfil exponencial, 3 e-folds |
| Monopolo plano biselado | no existe | — | Wm 18,4, Lm 14,0, bisel 4,6 mm; BW 100–150 % (según ellos) |

## Lo que RFLab enseña sobre lo que no nos funciona (09-12)

- **Resistencia de borde del parche: la nuestra estaba un 40 % baja.** `tipos._parche_rectangular_dims` da 199 Ω (conductancia simplificada); las integrales de Balanis con la conductancia mutua (`parches_directos.r_borde`) dan 321,4 Ω, que es la cifra de RFLab (321,5), y la resistencia de una sola ranura 1031,5 Ω (RFLab, 1032). Con ella la muesca de 50 Ω es de 10,7 mm (hoy 9,5 mm) y la de 100 Ω del array 2×2, de 9,0 mm (hoy 7,1 mm). Lo usan el parche rectangular con muesca, su transformador λ/4 y toda la red de `array_parches`. Barrido de la muesca en cola (`RF2_rect_muesca`).
- **Sus longitudes de primer orden salen cortas para nuestro simulador.** Usan εe = (εr+1)/2 = 2,7; nuestra εe calibrada con simulaciones (`eps_eff_monopolo`, ~1,66) da longitudes un 20–30 % mayores y es la que resuena (monopolo de 23,6 mm frente a sus 17,8; dipolo de ~43 frente a sus 35,5; director de la quasi-Yagi de 37,9 frente a 28,6). No hay que copiar sus cotas de dipolos y monopolos; sí sus proporciones (separaciones en λ0).
- **Parches de polarización circular: la solución era la sonda.** Esquinas cortadas (c = a/√(2Q0), 11 % del lado) o casi cuadrado (a(1 ± 1/(2Q0))), los dos con una sola sonda coaxial y sin red de fase, frente a nuestro `parche_circular` y `parche_cp`, que usaban línea por el borde (y no iban). Hecho en `parches_directos.py`; falta centrar.
- **Ranura en U y parásito acoplado (`parche_u`, `parche_gap`)**: sus cotas (ranura k·λ0/(2√εe), brazos Lu = (Ls − B + 2ws)/2, parásito 1,04 L a 1 mm) están implementadas. Nuestros `parche_ranura` y `parche_apilado` iban alimentados por línea.
- **Array en serie**: misma topología que `array_serie` (paso λg, enlaces de 100 Ω de 0,66 mm); sus 12,5 dBi son una estimación, no una simulación, así que no hay solución escondida: la pérdida de la línea y el FR4 (η 32 %) siguen ahí.
- **Quasi-Yagi**: sus proporciones (director a 0,85 del excitado, reflector-masa a 0,15 λ0, masa de 0,45 λ0 × 0,1 λ0, banda del 20–50 %) son más compactas que las nuestras (masa de 60 × 25 mm, director a 29,8 mm). Barrido con dipolo recto en cola (`RF2_quasi_yagi_recta`).
- **Espiral**: la suya (R 11,9 mm, 2,44–7,32 GHz) es la «pequeña» que ya vimos pegada a su corte; la nuestra de 27,7 mm con bobina da la polarización circular.

## Resultados de la simulación (09/10-12, FR4 de 1,6 mm, 2,4 GHz, GPU; `salidas/_barridos/RF1…RF4_*`)

Sin medir. Las constantes K y la posición de la sonda de `parches_directos.py` salen de aquí.

| Tipo | Mejor punto simulado | S11 | Banda −10 dB | D / η | Estado |
|---|---|---|---|---|---|
| `parche_disco` | radio 15,97 mm, sonda a 5,6 mm | −20,5 dB | 2401–2465 | 6,0 dBi / 49 % | adapta |
| `parche_sonda` | largo 27,04, sonda a 7 mm | −17,6 dB | 2422–2487 | 6,3 / 52 % | adapta |
| `parche_cp_truncado` | lado 27,07, corte 0,114·a, sonda a 6 mm | −13,0 dB | 2421–2533 | 6,2 / 52 % | **circular: razón axial 2,7 dB, RHCP**; con corte 0,09 sale 7,2 dB y con 0,14, 4,5 dB |
| `parche_casi_cuadrado` | lado 27,07, δ 0,013, sonda a 9 mm | −17,8 dB | 2414–2497 | 5,8 / 49 % | adapta pero AR 7,8 dB; con δ 0,03: AR 3,7 dB y −9,8 dB |
| `parche_triangular` | lado 35,9, sonda a 3 mm de la base | −15,0 dB | 2393–2456 | 5,8 / 47 % | adapta (la sonda va casi en la base) |
| `parche_gap` | largo ×1,02 (27,67), sonda a 8 mm | −17,4 dB | 2430–2468 | 6,9 / 25 % | adapta pero η 25 % y haz a 36° del cénit: el parásito lo inclina |
| `parche_corto` (λ/4, vías) | largo 13,09 | −9,9 dB | 2443–2458 | 4,5 / 32 % | casi |
| `mifa` | brazo 36,2 mm, toma a 4,0 mm | −15,9 dB | 2272–2741 | 3,0 / 89 % | **adapta con 469 MHz de banda** (la banda sale de la propia placa de masa de 16 mm) |
| `monopolo_bibanda` | alto 22,75 mm | −12,4 dB | 2310–2512 | 2,8 / 96 % | banda baja adapta; la alta (5,4 GHz) sin comprobar |
| `ila` | brazo 15,3, altura ×1,8 | −6,7 dB | — | 2,6 / 91 % | no llega |
| `ranura_anular` | radio 12,4 | −5,9 dB | — | 4,0 / 89 % | no llega (f 2400 con r = 12,4 mm) |
| `parche_u` | — | −0,5 a −0,9 dB | — | 5,9 / 20–37 % | no funciona en FR4 de 1,6 mm |
| `parche_e` | — | −1 a −2,7 dB | — | 4–5 / 1–15 % | no funciona |
| quasi-Yagi recta (`yagi_koch`, it. 0) | — | −2 a −3 dB | — | 8–9 dBi hacia +y, η 50–54 % | el haz sale bien pero no adapta |

**La muesca del rectangular no necesita más profundidad.** Con el largo bien centrado, muesca de 8 mm da −8,9 dB, 9,6 mm −8,3 dB, 10,7 mm −7,2 dB y 12 mm −5,5 dB: la mejor es la más corta, como con la sonda (7 mm). En FR4 la resistencia efectiva de borde baja a ~105 Ω por las pérdidas, así que la corrección de 199 a 321 Ω (que daría 10,7 mm) empeoraría el parche rectangular y el array en FR4. **No se aplica.** La cifra de 321 Ω vale para un sustrato sin pérdidas (PTFE); `parches_directos.r_con_perdidas` la reduce con tanδ.

## Qué hay que hacer (por orden)

1. **Sonda en los parches** (la hipótesis del usuario): opción `alimentacion` = 2 (coaxial por detrás) en `parche_rectangular` y `parche_circular`; posición con la fórmula de la ranura (R = Rb·cos²(πy/L)) o desde la Rin del modelo; puerto `pasante` con `alimentacion` = `(x, y)`. Exportación ya trata el coaxial pasante (NPTH con holgura).
2. **Polarización circular**: el parche casi cuadrado con sonda en la diagonal (`parche_cp` actual no va). Medir la razón axial en la simulación.
3. **U-slot y E con sonda**, y **parche circular de verdad** (hoy no existe).
4. **Gap-coupled** con el parásito como lo da RFLab.
5. **Tipos nuevos sencillos**: ILA, MIFA, ranura anular, triangular, parche λ/4 con vías, monopolo biselado, bibanda de dos tiras. Probarlos antes de dejarlos en la interfaz (regla del proyecto: no hay tipos sin simular).
6. **Mejoras de la interfaz**: peso del cobre (0,5/1/2 oz), Z0 de alimentación configurable, unidades en mil, SVG 1:1, calculadora de microstrip suelta. Dispersión de Kirschning-Jansen en `materiales` (importa a 5,8 GHz).

## Fórmulas anotadas (de libro, no de su código)

- Parche: modelo de línea de transmisión (Hammerstad εeff, ΔL), Rin en el borde por integral de conductancia, inset R = Rb·cos²(πy/L).
- Circular: modelo de cavidad TM11, radio efectivo con franja `ae = a·√(1 + 2h/(π·εr·a)·(ln(πa/2h) + 1,7726))`.
- CP: `c/a = 1/√(2·Q0)`, `Q0 = c0·√εe/(4·f·h)`; casi cuadrado `a(1 ± 1/(2·Q0))`.
- Triangular: `fr = 2c/(3·ae·√εr)`.
- LPDA: Carrel.
- Disco UWB: 2b + gap = 72/(f·√εe) mm con f en GHz. Plano rectangular: L + r + p ≈ 7,2/f cm.
- Microstrip: Hammerstad-Jensen estático + Kirschning-Jansen de dispersión.
