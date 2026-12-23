<p align="center"><img src="docs/logo/chirptenna_texto.png" alt="Chirptenna" width="560"></p>

# Chirptenna: generador de antenas para PCB

[![Comprobar](https://github.com/sqtactical/chirptenna/actions/workflows/comprobar.yml/badge.svg)](https://github.com/sqtactical/chirptenna/actions/workflows/comprobar.yml)

*[English version](README.en.md)*

> **Estado: alpha (v0.8.0-alpha).** Casi todo está validado solo en simulación. Se han fabricado y medido **seis antenas de
> 2,4 GHz**: tres adaptan en toda la banda (Sierpinski, Koch y dipolo), dos solo en parte (Yagi y parche) y una no adapta (J-pole de
> Koch); ver [Qué está medido](#qué-está-medido). Trátalo como un proyecto en desarrollo.
> **Se buscan medidas reales**: si fabricas una antena y la mides, compártela con
> la plantilla [«Medida real»](../../issues/new/choose). Cómo colaborar: [CONTRIBUTING.md](CONTRIBUTING.md).
> Cambios de cada versión: [CHANGELOG.md](CHANGELOG.md). Hoja de ruta: [ROADMAP.md](ROADMAP.md).

**Chirptenna** (de *chirp*, la modulación de LoRa, y *antenna*) es un programa que genera **antenas impresas en PCB** (fractales, directivas y de referencia) para una
frecuencia objetivo, las **ajusta simulándolas con openEMS** (FDTD) y las **exporta a KiCad,
Gerber y DXF** listas para fabricar. Tiene interfaz gráfica en el navegador y herramientas de
línea de comandos. Pensado para los nodos LoRa de Meshtastic (433 / 868 MHz) y para 2,4 GHz.

Incluye además el control de un **NanoVNA-H** (calibración en el PC y medida de antenas) y unos
**cupones de calibración** para medir la εr real del FR4, de modo que la simulación coincida con
las placas fabricadas.

## Qué está medido

Placas de JLCPCB en FR4 de 1,6 mm, medidas con un NanoVNA-H el 22-11 y el 28-11-2026, una unidad de cada una. **Solo se ha medido el
S11**: la ganancia, la eficiencia y los diagramas de este proyecto son siempre de simulación.

| Antena (2,4 GHz) | Mínimo simulado | Mínimo medido | Desvío | Peor S11 en 2400–2483,5 MHz | ¿Cubre la banda (≤ −10 dB)? |
|---|---|---|---|---|---|
| Monopolo de Sierpinski | 2476 MHz | 2502 MHz, −34 dB | +1,0 % | −20 dB | Sí |
| Dipolo recto con coaxial | 2464 MHz | 2542 MHz, −33 dB | +3,2 % | −14 dB | Sí |
| Monopolo de Koch con puentes de ajuste | banda 2181–2484 MHz | banda 2317–≥ 2700 MHz | ~+6 % (borde bajo) | −11 dB | Sí |
| Yagi recta de 2 directores | 2447 MHz | 2534 MHz, −12 dB | +3,6 % | −8 dB | No: 2481–2582 MHz |
| Parche rectangular | 2438 MHz | 2419 MHz, −12 dB | −0,8 % | −4 dB | No: 2408–2430 MHz |
| J-pole de Koch | 2460 MHz | no adapta | — | −0,3 dB | No |

No se ha fabricado nada a 868 MHz, a 5,8 GHz ni en PTFE. La εr del FR4 sigue sin cerrar: los cupones dan 4,2–4,55 comparados con la
simulación 3D y 4,9–5,0 con fórmulas; el programa usa 4,5. El detalle está en
[`docs/desarrollo/placas_pedidas_2G4.md`](docs/desarrollo/placas_pedidas_2G4.md) y el resumen de qué es real y qué no, en
[`docs/ESTADO_REAL.md`](docs/ESTADO_REAL.md).

## Qué hace

1. Eliges el tipo de antena, la banda (433, 868, 915 ISM, 1,2 GHz radioaficionado, GPS L1, Iridium, 2,4 GHz, 5,8 GHz u otra; 433 MHz y las bandas a mano están sin simular, y a 5,8 GHz el FR4 pierde mucho) y el sustrato.
2. El programa dimensiona la antena con fórmulas **calibradas con simulaciones anteriores** y
   comprueba las reglas de fabricación de JLC.
3. Opcionalmente la **simula con openEMS** y ajusta su tamaño hasta que resuena en la frecuencia
   pedida (S11, carta de Smith, diagrama de radiación, ganancia y eficiencia).
4. La exporta: placa de prueba de KiCad con SMA de canto o IPEX, Gerber con taladros para JLC,
   DXF y huella para usarla dentro de otra placa. Pasa el DRC de KiCad y rotula la serigrafía con el
   logo de Chirptenna y las inscripciones que elijas (tipo y frecuencia, resultado de la simulación,
   licencia, fecha, texto libre…).
5. Puede añadir **ajuste tras fabricar** sin componentes: sobrelargo con marcas de corte rotuladas
   en MHz y tramos que se cierran con un puente de estaño (o red en π opcional).
6. Guarda cada diseño en **Mis diseños** (`Documentos\Chirptenna\disenos`) con su simulación, su
   exportación y sus medidas, y un **asistente del NanoVNA** te guía: calibrar en el rango de la
   antena, comprobar, medir (también en vivo mientras cortas) y qué cortar o qué poner en la red en π,
   con la curva medida superpuesta a la simulada.
7. Las Yagi y el panel pueden llevar **recortes de aligerado**: ventanas sin FR4 entre el cobre y el
   borde. Simúlalas antes de fabricar: la frecuencia sube un poco y la Yagi aligerada de 2,4 GHz deja de adaptar.
8. **Interfaz en castellano, inglés, francés y alemán** (selector en la cabecera; también en la web lite). Los
   idiomas son ficheros `antenas/idiomas/<código>.json`: añadir otro es traducir un fichero.
9. **Aceleración por GPU** (experimental, tarjetas NVIDIA): con un openEMS compilado con motor GPU, las simulaciones
   van ~10 veces más rápido. La frecuencia, el S11 y la impedancia coinciden con la CPU; la ganancia y la eficiencia
   salen algo altas, así que confirma el diseño final en CPU. Cómo compilarlo: [`docs/GPU.md`](docs/GPU.md) (guía reconstruida, aún sin verificar desde cero).

10. **Pone la antena en una placa ya hecha** (experimental): subes el .zip de Gerber, marcas el pin de RF y coloca la antena, vacía su zona, traza la
    línea de 50 Ω, avisa de lo que puede dar problemas y te devuelve los Gerber. En el escritorio, además, la simula en tu placa. Ninguna fabricada todavía.

## Capturas

**Elegir antena**: al entrar, una galería de tipos agrupados por uso, con dibujo, descripción y estado.

![Galería de tipos de antena](docs/capturas/galeria.png)

**Diseño**: eliges tipo y banda, y el programa dimensiona la antena y avisa de sus problemas conocidos.

![Pestaña Diseño con un monopolo de Sierpinski a 2,4 GHz](docs/capturas/diseno.png)

**Simulación con openEMS**: S11, ROE, carta de Smith con la banda marcada, diagrama de radiación y
diagrama 3D con la placa dentro (aquí, una Yagi de 2450 MHz: 7,2 dBi hacia los directores).

![Pestaña Simulación de una Yagi de 2450 MHz](docs/capturas/simulacion.png)

**Fabricar**: reglas de JLC, exportación a KiCad, Gerber y DXF, y las inscripciones de la serigrafía.

![Pestaña Fabricar con las comprobaciones, la exportación y la serigrafía](docs/capturas/fabricar.png)

La placa resultante (render de KiCad): cara superior y cara inferior con el logo y las inscripciones.

<p align="center"><img src="docs/capturas/placa_yagi.png" alt="Placa de la Yagi: cara superior e inferior" width="640"></p>

**Medir**: asistente del NanoVNA (conectar, calibrar, comprobar, medir) con la medida superpuesta a la simulación.

![Pestaña Medir con el asistente del NanoVNA](docs/capturas/medir.png)

## Tipos de antena

Los datos son del mejor diseño de cada tipo. «Validada en simulación» quiere decir que openEMS la da adaptada (S11 ≤ −10 dB) en toda la
banda y radiando; no que se haya medido. Las ganancias incluyen las pérdidas.

<!-- tipos:inicio (lo escribe herramientas/estado_real.py) -->

📏 Medida · ✅ Validada en simulación · ⚠️ Banda incompleta · 🧪 Pendiente de validación · ❌ No funciona

### Nodo portátil u omnidireccional

| | Tipo | Estado |
|---|---|---|
| 📏 | Monopolo de Koch | Fabricado y medido a 2,4 GHz (28-11): S11 ≤ −11 dB en toda la banda ISM; resuena algo más alto que en simulación. Simulado de 868 MHz a 5,8 GHz |
| 📏 | Monopolo de Sierpinski | Fabricado y medido a 2,4 GHz (22-11): 2502 MHz, +1,0 % sobre lo simulado, y S11 ≤ −20 dB en toda la banda ISM. Simulado de 868 MHz a 5,8 GHz |
| ✅ | Monopolo recto (referencia) | Validada en simulación (de 868 MHz a 5,8 GHz) |
| ✅ | Monopolo en meandro (referencia compacta) | Validada en simulación (de 868 MHz a 5,8 GHz) |
| ✅ | Antena F invertida (J-pole en F) | Validada en simulación (de 868 MHz a 5,8 GHz en FR4; en PTFE a 2,4 GHz, −19 dB) |
| ✅ | Antena PIFA (F invertida plana) | Validada en simulación (868 MHz, 1,2, 2,4 y 5,8 GHz en FR4; en PTFE a 2,4 GHz, −17 dB) |
| ✅ | Antena L invertida (ILA) | Validada en simulación a 2,4 GHz en FR4: −17,2 dB, banda 2295–2678 MHz, 2,4 dBi, η 94 %. En PTFE se queda en −7,4 dB |
| ✅ | Antena F invertida en meandro (MIFA) | Validada en simulación a 2,4 GHz en FR4: −15,3 dB, banda 2272–2741 MHz, 2,5 dBi, η 89 %. En PTFE no adapta (−3 dB) |
| ⚠️ | Monopolo de dos tiras (dos bandas) | Simulado: la banda de 2,4 GHz va (FR4, −10 a −13 dB con cuatro mallas), pero la de 5–6 GHz no (−3 dB): todavía no es de dos bandas |

### Enlace fijo o directiva

| | Tipo | Estado |
|---|---|---|
| ✅ | Panel de dipolos 2×2 / 4×4 sobre reflector (directivo) | Validada en simulación (2×2 con dipolos o Sierpinski, 2,4 GHz) |
| ✅ | Vivaldi antipodal | Validada en simulación (2,4 GHz en dos perfiles, banda ancha y alta ganancia; 5,8 GHz) |
| ✅ | Log-periódica de dipolos | Validada en simulación a 2,4 GHz: FR4 −16,6 dB, 6,9 dBi, η 84 %; PTFE −17 a −27 dB con tres mallas, 7,0–7,5 dBi |
| ⚠️ | Parche rectangular (referencia) | Fabricado y medido a 2,4 GHz (28-11): 2419 MHz, −0,8 % sobre lo simulado, pero con 21 MHz de banda no cubre la ISM. A 5,8 GHz con ranura sí adapta (solo simulado) |
| ⚠️ | Yagi impresa de doble cara con boom (directiva) | Fabricada y medida a 2,4 GHz (22-11, recta): 2534 MHz, +3,6 % sobre lo simulado, y −8 dB en la parte baja de la ISM. En simulación adapta a 868 MHz, 2,4 y 5,8 GHz (en PTFE, −19 dB y 5,8 dBi) |
| ⚠️ | Parche rectangular con sonda | Simulado a 2,4 GHz en FR4: adapta de 2422 a 2487 MHz (−17,6 dB, 3,5 dBi, η 52 %), sin cubrir toda la ISM; en PTFE no adapta |
| ⚠️ | Parche circular (modo TM11) | Simulado a 2,4 GHz en FR4: adapta de 2401 a 2465 MHz (−20,5 dB, 2,9 dBi, η 49 %), sin cubrir toda la ISM; en PTFE no adapta |
| ⚠️ | Parche en E (sonda) | Simulado a 2,4 GHz en FR4: adapta de 2421 a 2482 MHz (−19 dB, 3,8 dBi, η 54 %), sin cubrir toda la ISM; en PTFE, −7,5 dB en el peor punto, 7 dBi y η 94 % |
| ⚠️ | Parche con parásito acoplado por el borde (sonda o muesca) | Simulado a 2,4 GHz: en PTFE de 1,52 mm adapta en 40–70 MHz según la malla (7,7 dBi, η 93 %, haz a 15°), sin cubrir toda la ISM; en FR4 η 37 % |
| ⚠️ | Parche triangular equilátero (sonda) | Simulado a 2,4 GHz en FR4: adapta de 2393 a 2456 MHz (−15,0 dB, 2,5 dBi, η 47 %), sin cubrir toda la ISM; en PTFE no adapta |
| 🧪 | Moxon (rectángulo directivo) | Simulado a 2,4 GHz: con los valores por defecto −3,6 dB; optimizado a mano −16,9 dB, 5,6 dBi, F/B 19 dB con tres mallas. Los valores por defecto aún no son los optimizados. En PTFE no adapta (−4,3 dB) |
| 🧪 | Array de parches en serie | Simulado a 2,4 GHz: en FR4 adapta (−15,8 dB) pero con η 32 %; en PTFE de 1,65 mm, −10,5 dB justos, 9,8 dBi y η 90 %, con el haz a 24° y una sola malla |
| ❌ | Ranuras en guía SIW | Simulada a 2,4 GHz: en FR4 adapta pero con η 12 %; en PTFE η 78 % y 7,7 dBi, pero no adapta (−2,1 dB) |
| ❌ | Parche con ranura en U (sonda) | No adapta en simulación: −5,6 dB en FR4 de 1,6 mm y −4,8 dB en PTFE (η 92 %, 6,5 dBi) |
| ❌ | Parche de λ/4 con vías (mitad de área) | Simulado a 2,4 GHz: en FR4 adapta en ~40 MHz pero casi no radia (η 32 %, −0,4 dBi); en PTFE η 90 % pero no adapta (−2,7 dB) |

### Sin plano de masa

| | Tipo | Estado |
|---|---|---|
| 📏 | Dipolo impreso (recto o de Koch) | Fabricado y medido a 2,4 GHz (28-11, recto con coaxial): 2542 MHz, +3,2 % sobre lo simulado, y S11 ≤ −13 dB en toda la banda ISM. Simulado de 868 MHz a 5,8 GHz |
| ✅ | Dipolo con manga (sleeve) | Validada en simulación (de 868 MHz a 5,8 GHz) |
| ✅ | Dipolo bowtie (pajarita) | Validada en simulación (bowtie y bowtie de Sierpinski; de 868 MHz a 5,8 GHz) |
| ✅ | Colineal de dipolos en serie (línea microstrip) | Validada en simulación (2,4 GHz) |
| ✅ | J-pole impresa | Validada en simulación (de 868 MHz a 2,4 GHz; a 2,4 GHz, justa: de −6 a −12 dB según la malla). Sin masa: el cable influye |
| ✅ | Dipolo plegado | Validada en simulación a 2,4 GHz en FR4 (−14 dB, 2,0 dBi, η 89 %); en PTFE se queda en −9,2 dB a 2,4 GHz y adapta a 868 MHz (−12 dB) |
| ✅ | Dipolo de bigotes (abanico) | Validada en simulación con varias mallas a 2,4 GHz (FR4, −17 a −27 dB; PTFE, −20 a −25 dB); en PTFE, también a 868 MHz y 5,8 GHz |
| 🧪 | J-pole de Koch (fractal) | La placa de 2,4 GHz, fabricada y medida (28-11), no adapta (−0,3 a −1,5 dB). Hay diseños optimizados solo simulados. A 868 MHz y 1,2 GHz adapta en simulación |

### Solo recepción (RX)

| | Tipo | Estado |
|---|---|---|
| ✅ | Parche casi cuadrado (circular, sonda en la diagonal) | Validada en simulación a 2,4 GHz en FR4, con una sola malla: banda 2380–2538 MHz, circular a izquierdas con razón axial de 3,3 dB, 3,1 dBi, η 50 %. En PTFE no adapta (−6,4 dB) |
| ⚠️ | Monopolo plano de banda ancha (UWB) | Simulado: a 2,4 GHz −18 dB, 3,2 dBi, η 97 %; en banda ancha se queda en −8,6 dB entre 5 y 8 GHz |
| ⚠️ | Parche de polarización circular (esquinas cortadas, sonda) | Simulado a 2,4 GHz en FR4: adapta de 2421 a 2533 MHz (−13,0 dB, 3,4 dBi, η 52 %), circular a derechas con razón axial de 2,7 dB; el corte es crítico. En PTFE no adapta |
| 🧪 | Hélice cuadrifilar en flex (GPS) | Solo geometría, vista 3D y tira de flex: no se simula desde la interfaz |
| 🧪 | Espiral de Arquímedes | Simulada a 2,4 GHz (24-11): radio de 27,7 mm, razón axial 0,9 dB, η 86 %; adapta con una bobina en serie de 3,5 nH (−19,8 dB por circuito, sin comprobar en FDTD ni medido) |
| 🧪 | Torniquete (dipolos cruzados) | Simulado a 2,4 GHz: adapta (FR4 −17 dB; PTFE −16 a −24 dB con tres mallas), pero la razón axial es de 9–13 dB: no da polarización circular |
| 🧪 | Monopolo UWB con línea coplanar (CPW) | Recién añadido, sin simular ni validar: falta el puerto coplanar en el simulador |
| ❌ | Parche circular (doble alimentación) | No adapta: a 2,4 GHz −1,2 dB (η 7,5 %); centrado en GNSS L1 (24-11) −5,4 dB, Z ≈ 20 Ω, η 26 % y razón axial de 10 dB. La alimentación por dos bordes está por revisar |

### Superdirectivas

| | Tipo | Estado |
|---|---|---|
| ✅ | Superdirectiva de dos tiras | Validada en simulación a 2,4 GHz: en FR4 −13,6 dB, 5,3 dBi y haz hacia −y; en PTFE −10 a −18 dB según la malla, 4,5 dBi y haz hacia +y |
| ✅ | Yagi supergain (directores muy juntos) | Validada en simulación: a 2,4 GHz −12,5 dB, 5,3 dBi, η 90 %; a 868 MHz −24 dB, 5,2 dBi. A 5,8 GHz el haz sale hacia atrás |
| ✅ | Fuente de Huygens planar (dipolo + bucle) | Validada en simulación a 2,4 GHz con el bucle parásito: FR4 −12 dB, 4,0 dBi, η 91 %; PTFE −12 a −18 dB, 3,4 dBi. El bucle conectado no funciona |
| ✅ | Array superdirectivo de dos dipolos alimentados | Validada en simulación a 2,4 GHz solo con reflector y 4 dipolos en PTFE de 1,52 mm: −11 dB, 11,7 dBi, η 97 %. En FR4, 8 dBi y η 61 %; sin reflector no funciona |
| ❌ | Par de bucles superdirectivo | Simulada (06-12): R de entrada de 2–9 Ω, no adapta |

### RFID y NFC

| | Tipo | Estado |
|---|---|---|
| 🧪 | Bobina RFID de 13,56 MHz (NFC / HF) | Cálculo con la fórmula de Mohan (02-12), sin simular ni medir; Q y capacidad parásita orientativas |
| 🧪 | Etiqueta RFID UHF (868/915 MHz) | Recién añadida (02-12): geometría y figura de mérito, sin simular ni medir |

### Experimentales

| | Tipo | Estado |
|---|---|---|
| ✅ | Monopolo de punta de flecha de Sierpinski | Validada en simulación a 2,4 GHz con la iteración 1 (las iteraciones 2 y 3 no adaptan) |
| ⚠️ | Parche de Minkowski | Simulado a 2,4 GHz: adapta en ~40 MHz con η ~33 % en FR4; en PTFE η 89 % pero no adapta (−3,4 dB) |
| ⚠️ | Parche con parásito acoplado (alternativa plana al apilado) | Simulado a 2,4 GHz: en PTFE adapta de 2425 a 2465 MHz (7,3 dBi, η 91 %), sin cubrir la ISM; en FR4 no adapta (−2,8 dB) |
| ⚠️ | Colineal Franklin (horquillas) | Simulada a 2,4 GHz: adapta en 62 MHz, sin cubrir la ISM, y con poca ganancia (~2,8 dBi) |
| 🧪 | Quasi-Yagi impresa con dipolo de Koch (directiva) | Con Koch (por defecto) radia hacia atrás. Recta (iteración 0) y optimizada: −9,7 dB y 6,8 dBi en FR4, −11,5 dB y 7,7 dBi en PTFE, con una sola malla |
| 🧪 | Array de parches 2×2 / 4×4 (directivo) | Sin terminar de validar: en FR4 resuena un 16 % baja con η ~22 %; en PTFE solo hay un punto, sin centrar (−0,1 dB) |
| 🧪 | Bucle impreso (pequeño, con condensador y red en π) | Simulado (868 MHz y 2,4 GHz): adapta con la red en L calculada; η ~40–50 %, banda estrecha |
| 🧪 | Dipolo en V (dos alas) | Simulado a 2,4 GHz con una sola malla (alas de 15 a 40°: −16 a −20 dB, 2,4–2,8 dBi); la unión soldada no está modelada |
| 🧪 | Reflector de esquina (dipolo + 2 placas) | Una sola simulación a 2,4 GHz, con 90° (−14 dB, 11 dBi, η 95 %); falta repetirla con otras mallas |
| 🧪 | Hélice de modo normal en flex | Simulada a 2,4 GHz sin centrar: no adapta (−2 a −6 dB) |
| 🧪 | Yagi en cruz (dos placas encajadas) | Solo geometría y vista 3D: dos placas con dos conectores, no se simula desde la interfaz |
| 🧪 | Antena de ranura | Simulada a 2,4 GHz en FR4: optimizada llega a −24,7 dB en toda la ISM (4,8 dBi, η 73 %, una sola malla), pero los valores por defecto aún no son esos. En PTFE no adapta (−3,7 dB) |
| ❌ | Monopolo de Hilbert | No funciona sin red en π |
| ❌ | Parche de polarización circular (esquinas cortadas) | No adapta ni da polarización circular en simulación (FR4: −4 a −6 dB, razón axial ≥ 6 dB; PTFE: −3,7 dB) |
| ❌ | Parche con ranura en U | No adapta en simulación: −4,1 dB en FR4 (η 29 %) y −1,5 dB en PTFE (η 83 %) |
| ❌ | Colineal coaxial impresa (COCO) | No adapta bien ni radia con eficiencia en FR4 (−4 dB, η 24–35 %) |
| ❌ | Array de 2 dipolos bowtie con línea de retardo | Simulado (17-11): sin desfase adapta (−12 dB, 3,3 dBi), pero el retardo no inclina el haz y lo desadapta |
| ❌ | Yagi bibanda (2,4 + 5,8 GHz en una placa) | Simulada (24-11): a 5,8 GHz adapta (−10,5 a −20,5 dB) pero a 2,4 GHz no (−1,7 dB en 9 variantes): el tramo de línea hasta el dipolo alto hace de stub sobre el bajo |
| ❌ | Ranura anular alimentada por microstrip | No adapta en simulación (−5,6 dB en FR4 y −5,0 dB en PTFE), aunque radia bien (~4 dBi, η ≥ 90 %) |

<!-- tipos:fin -->

Opciones que cambian el tipo: «Bandas» (868 MHz y 2,4 GHz a la vez en Sierpinski, J-pole e IFA), «Construcción = módulos» en la colineal
y la antena **integrada** en tu propia placa (IFA y monopolos recto, de Koch y en meandro). Fuera de la interfaz hay bancos de pruebas en `herramientas/`
(hélice cuadrifilar con dos puertos, torniquete, IFA de tres bandas).

## Sustratos

| Sustrato | εr | tanδ | Grosores | Estado |
|---|---|---|---|---|
| FR4 de JLC | 4,5 | 0,02 | 0,8 / 1,0 / 1,2 / 1,6 mm | el de todas las placas medidas; εr sin cerrar (4,2–4,55 en los cupones, según la simulación 3D) |
| Rogers RO4350B | 3,66 | 0,0037 | 0,76 / 1,52 mm | grosores sin confirmar en JLC |
| PTFE («teflón») ZYF255DA, ZYF265D, ZYF300CA-C, ZYF300CA-P | 2,55 / 2,65 / 2,94 / 3,0 | 0,0016–0,0019 | 0,65 / 0,76 / 0,9 / 1,52 / 1,65 mm | [página de alta frecuencia de JLC](https://jlcpcb.com/pcb-fabrication/high-frequency-pcb): 2 capas, 1 oz, ENIG, pista y hueco ≥ 0,1 mm; εr y tanδ del laminador, sin medir; 0,76 y 1,52 mm sin confirmar en JLC. Nada fabricado todavía |
| Flex de poliimida (JLC) | 3,3 | ~0,004 | 25 / 50 µm | [capacidades de flex](https://jlcpcb.com/capabilities/flex-pcb-capabilities): sin impedancia controlada (una microstrip de 50 Ω saldría de 0,06–0,12 mm), así que solo sirven los tipos con el coaxial soldado en la antena; se simula plano y sin coverlay |

Con un sustrato nuevo, pulsa «Ajustar tamaño a la frecuencia» y elige las reglas «JLC alta frecuencia y flex (0,1 mm)». Las estimaciones calibradas son de FR4.

## ⚠️ Problemas conocidos

Estos son los que afectan a varios tipos o a una opción. Los de cada tipo están en la tabla de arriba y, con más detalle, en la interfaz: salen al elegir el
tipo y al exportar.

| Tema | Qué pasa |
|---|---|
| La frecuencia real no es la simulada | En las placas medidas el mínimo sale entre un 0,8 % por debajo y un 3,6 % por encima, y la simulación cambia un 2–4 % con la malla. Mide siempre antes de dar una antena por buena, y usa las opciones de ajuste. |
| Marcas de corte y puentes | En el Koch medido cada puente baja la frecuencia un 2–3 %, menos de la mitad del 6,3 % que calcula el programa. Mide después de cada paso. |
| Antenas sin plano de masa (dipolos, J-pole) | El cable forma parte de la antena. La J-pole de Koch fabricada no adapta, y es la causa más probable (sin demostrar): cable corto y un choque junto a la toma. |
| Parches | Banda estrecha: 40–80 MHz simulados en FR4 de 1,6 mm y 21 MHz en la placa medida; no cubren los 83,5 MHz de la banda de 2,4 GHz. η ~50 % y ~3 dBi en FR4. El PTFE sube la η al ~90 % y la ganancia a ~7 dBi, pero no ensancha la banda: ningún parche suelto la cubre. |
| Polarización circular | En simulación solo la dan el parche de esquinas cortadas con sonda, el casi cuadrado y la espiral con bobina. El torniquete, el parche de esquinas cortadas alimentado por línea y el de doble alimentación, no. |
| Conector IPEX | El monopolo recto con masa automática adapta mal (−6,9 dB); con masa manual de 25 × 40 mm, bien (−14,6 dB). Con SMA no pasa. |
| Dos bandas (J-pole e IFA) | Frágil: con una malla de 1 mm dan −11 dB en las dos bandas; con otras, la banda alta cae a −3…−7 dB. Elige la banda **baja** en la barra del diseño. El Sierpinski de dos bandas es más fiable. Sin medir. |
| Yagi con boom | Solo con elementos rectos y alimentación directa. Con dipolo plegado o Koch de iteración 1 radia hacia atrás; el transformador λ/4 deja ~50 MHz de banda y η ~55 %. |
| Recortes de aligerado | En la Yagi de 2,4 GHz con el margen por defecto la adaptación cae a −2,3 dB y el haz se invierte (con 6 mm, −6,0 dB); en el panel de 2,4 GHz, −7,8 dB. A 868 MHz y 5,8 GHz casi no cambian. Simula antes de fabricar. |
| Panel de dipolos | El ajuste no itera la frecuencia: el tamaño está calibrado con el 2×2 a 2,4 y 5,8 GHz; a 5,8 GHz depende mucho de la malla y a 868 MHz no se ha simulado. |
| Superdirectivas y arrays | Banda estrecha y muy sensibles a la malla y a las tolerancias; las de componente dependen de su valor real. |
| Bucle | R de entrada de 3–15 Ω: necesita la red en π, que calcula el programa. η 40–50 %. |
| Flex (poliimida) | Simulado plano y sin coverlay: dipolo, bowtie y J-pole adaptan a 2,4 GHz. Doblado o pegado a una superficie, la frecuencia cambia. |
| Otras bandas | A 5,8 GHz hay 13 tipos que adaptan en simulación con el diseño centrado; a 868 MHz, la mayoría de los monopolos y dipolos. 433 MHz y las bandas a mano no se han simulado. |

Los detalles de cada simulación y los errores encontrados por el camino están en
[`CLAUDE.md`](CLAUDE.md) (lecciones aprendidas), [`RETOMAR.md`](RETOMAR.md) (estado),
[`docs/desarrollo/campana_18-22-12.md`](docs/desarrollo/campana_18-22-12.md) (última campaña, FR4 y PTFE) y
[`docs/desarrollo/historial.md`](docs/desarrollo/historial.md) (diario de desarrollo).

## Requisitos

- **Windows 10/11** de 64 bits (es donde se ha desarrollado; el código no depende de él salvo las
  rutas por defecto).
- **Python 3.13 o 3.14** (las wheels de openEMS 0.37 solo existen para esas versiones).
- **openEMS v0.37** con sus wheels de Python (`openEMS`, `CSXCAD`).
- **KiCad 8 o posterior** (`kicad-cli`, probado con la 10) para generar los Gerber y pasar el DRC.
  Sin él se exportan el `.kicad_pcb` y el DXF, pero no los Gerber.
- Opcional: un **NanoVNA-H** (firmware DiSlord) para medir.

## Pruébalo sin instalar

**[Chirptenna web lite](https://sqtactical.github.io/chirptenna/)**: diseña la antena en el navegador y descárgala
para **KiCad** (`.kicad_pcb`, huella, DXF y `diseno.json`). Todo se calcula en tu navegador (Python con Pyodide),
sin enviar nada a ningún servidor. No simula ni pasa el DRC de KiCad: abre la placa en KiCad, pasa su DRC y saca
allí los Gerber (el zip trae un LÉEME con los pasos). Para simular y medir, instala la aplicación.

## Instalación

**Sin saber nada de Python:** descarga el ZIP de la última versión en
[Releases](https://github.com/sqtactical/chirptenna/releases), haz doble clic en **`instalar.bat`** y luego abre el
programa con el acceso directo del escritorio o con **`iniciar.bat`**. El instalador descarga Python y
openEMS de sus páginas oficiales (comprobando la firma y el SHA-256), crea el entorno e instala los
paquetes, sin permisos de administrador. Guía paso a paso, problemas frecuentes, desinstalación e
instalación manual: **[INSTALAR.md](INSTALAR.md)**.

**Manual de uso:** **[MANUAL.md](MANUAL.md)** (inglés: [MANUAL.en.md](MANUAL.en.md)). Cubre cada pestaña, cómo medir con el NanoVNA y cómo
ajustar la antena fabricada (marcas de corte, puentes y **red en π**, con ejemplos y qué componentes comprar).

## Uso

**Interfaz gráfica** (http://localhost:8080):

```bash
%LOCALAPPDATA%\antenas\venv\Scripts\python.exe gui/app.py
```

Las pestañas siguen el orden de trabajo: **Diseño → Simulación → Fabricar → Medir → Mis diseños**.
La carpeta de los diseños se puede cambiar con la variable de entorno `CHIRPTENNA_DISENOS`.

**Simular y ajustar varios diseños desde la línea de comandos** (resultados en la carpeta indicada):

```bash
python -m antenas.validar_lote salidas/lote --malla adaptada --hilos 6 monopolo_recto:866.5:normal "dipolo:2441.75:normal:{\"alimentacion\":1}"
```

**Cola de simulaciones** (dos trabajadores a la vez como máximo):

```bash
python herramientas/cola.py añadir mi_trabajo python -m antenas.validar_lote salidas/lote monopolo_koch:2441.75:normal
```

```bash
python herramientas/cola.py trabajar --hilos 6
```

**Recalibrar las estimaciones** con todas las simulaciones hechas:

```bash
python herramientas/calibrar_estimaciones.py
```

**Generar los cupones de calibración de εr**:

```bash
cd cupon && python generar_cupon.py
```

Las simulaciones son lentas: de minutos (monopolos a 2,4 GHz) a horas (arrays, o cualquier cosa a
868 MHz con pistas finas). Se guardan en caché en `%TEMP%\antenas_sim`.

## Estructura

| Carpeta | Contenido |
|---|---|
| `antenas/` | Paquete principal: catálogo (`tipos`), geometría, generadores, simulación con openEMS, ajuste, exportación, consejos |
| `gui/` | Interfaz NiceGUI |
| `vna/` | Control del NanoVNA, calibración en el PC y medidas |
| `cupon/` | Generador de cupones de εr y simulación de sus anillos |
| `fase0/` | Validación inicial de openEMS (dipolo y monopolo) |
| `referencias/` | Modelos de antenas comerciales para comparar simulación y medida |
| `herramientas/` | Cola de simulaciones, calibración de estimaciones, diagnósticos |
| `analisis/`, `placa_sim/` | Herramientas para estudiar placas existentes a partir de sus Gerber |
| `docs/logo/` | Logo (un grillo con antenas de Koch) y el script que lo genera |

`salidas/` (exportaciones), `placas/` (Gerber de terceros) y los cupones generados no están en el
repositorio: se regeneran con el programa.

## Licencia

- **Código:** [GNU AGPL v3.0](LICENSE) (la v0.1.0-alpha se publicó con GPL v3.0; las siguientes, con AGPL).
  Puedes usarlo, modificarlo y venderlo, pero si distribuyes una versión modificada **o la ofreces como
  servicio por internet**, tienes que publicar su código fuente con la misma licencia.
- **Diseños publicados por el autor** (antenas y cupones exportados): [CC BY-NC 4.0](LICENSE-DISENOS.md).
- Los diseños que generes tú con el programa son tuyos.
