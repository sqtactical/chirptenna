# Chirptenna · hoja de ruta

Plan a medio plazo del proyecto (escrito el 11-11-2026, tras la v0.3.0-alpha). El estado del día a día está en
[`RETOMAR.md`](RETOMAR.md); lo estable (estructura, reglas, lecciones) en [`CLAUDE.md`](CLAUDE.md). Este archivo dice
**hacia dónde va el proyecto y en qué orden**: al terminar una tarea de aquí, márcala (`[x]`) y anota la fecha.

## Objetivo

Que Chirptenna sirva para **integrar una antena en la PCB de un producto real** (tracker, nodo LoRa, mando,
sensor), no solo para generar antenas sueltas con su conector. Eso exige tres cosas, por este orden:

1. **Confianza**: que lo simulado coincida con lo medido (hoy casi todo está validado solo en simulación; medidas hasta ahora seis antenas de 2,4 GHz, con −0,8 a +6 % de desvío en f y una que no adapta, y los cupones A y B).
2. **Integración**: que la antena se diseñe con la placa, la masa y el entorno del producto, y se lleve a KiCad
   como parte de ese diseño.
3. **Adaptación**: que el programa calcule y simule la red de adaptación de cualquier antena, porque dentro de un
   producto ninguna antena queda en 50 Ω sin ella.

## Principios

- **Medir antes de ampliar.** No se añaden tipos nuevos hasta cerrar la fase 1. Un tipo medido vale más que diez
  simulados. *(23-11: excepción pedida por el usuario tras medir los cupones y dos antenas el 22-11: dipolo plegado, Moxon, log-periódica,
  ranura, espiral y torniquete, marcados «pendiente» hasta simularlos y medirlos; ver `antenas/planares.py`. El 23–24-11,
  también a petición suya: cuatro planares más, bandas de recepción, `yagi_cruz` y `yagi_bibanda`; en diciembre, los trece de RFLab, RFID y superdirectivas. Hoy son 66 tipos y seis medidos: la excepción se ha
  convertido en norma y hay que cortarla.)*
- **Menos tipos, mejor hechos.** Cada tipo cuesta galería, avisos, tres traducciones, dos README y manual. Lo que
  no funciona se aparta de la vista.
- **La malla manda.** Ningún resultado se da por bueno con un solo paso de malla si el tipo es sensible (bibanda,
  panel, arrays).
- **Honestidad en los estados.** «Validada» significa simulada en toda la banda; «Medida», una placa que la cubre; «Banda incompleta», que solo adapta en una parte (22-12).

## Guías paso a paso

Este archivo es el índice. Cada tarea está desarrollada (quién la hace, archivos, pasos, cómo probarla y cuándo
está hecha) en `docs/desarrollo/roadmap/`:

| Guía | Contenido |
|---|---|
| [`00_como_trabajar.md`](docs/desarrollo/roadmap/00_como_trabajar.md) | **Leer primero**: comandos, reglas, definición de «hecho», informe y cuándo preguntar |
| [`fase1.md`](docs/desarrollo/roadmap/fase1.md) | F1.1–F1.11: predicciones, cupones y εr, medir antenas, comparar, malla, recalibrar, estado «Medida» |
| [`fase2.md`](docs/desarrollo/roadmap/fase2.md) | F2.1–F2.10: galería, verificación de malla, panel, bibanda, bucle, segundo pedido, GPU, pruebas |
| [`fase3.md`](docs/desarrollo/roadmap/fase3.md) | F3.1–F3.10: antena integrada, huella con zona de exclusión, pad de RF, 4 capas, importar KiCad, entorno, tolerancias |
| [`fase4.md`](docs/desarrollo/roadmap/fase4.md) | F4.1–F4.6: componentes concentrados, adaptación automática, analizadores, informe; lista de la v1.0 |
| [`ideas.md`](docs/desarrollo/roadmap/ideas.md) | I1–I15: primer experimento barato de cada idea y criterio para seguir o abandonar |

Sin hardware se pueden adelantar ya: F1.1, F1.2 y F2.2–F2.6.

## Avance (22-12-2026)

| Fase | Hechas | En curso o en parte | Sin empezar | Qué la frena |
|---|---|---|---|---|
| 1 · Medir | 3 de 9 | 4 (εr, malla, estado «Medida», ajuste) | 2 | Explicar los desvíos: repetir medidas con otra unidad y otro cable, y el +6…9 % del S30 (sospecha: el SMA) |
| 2 · Consolidar | 7 de 9 | — | 2 | Datos de la Yagi comercial B; segundo pedido a JLC |
| 3 · Integración | 3 de 9 | 5 | 1 (antena chip) | Probar con una placa real del usuario y en KiCad con interfaz |
| 4 · Adaptación y medida | 1 de 6 | 3 | 2 | Una antena real adaptada; la red en FDTD no casa con el circuito |
| 5 · v1.0 | 0 de 5 | 1 (6 tipos medidos de 8–10, 3 cubren la banda; ninguno a 868 MHz) | 4 | Segundo pedido a JLC |

Las fases 2–4 avanzaron sin hardware mientras llegaban las placas; la fase 1 es ahora el cuello de botella. Desde el
22-11 se han añadido además unos 35 tipos por petición del usuario, contra el principio de «medir antes de ampliar»; ninguno
de ellos está medido. El estado de cada uno, en [`docs/ESTADO_REAL.md`](docs/ESTADO_REAL.md).

## Fase 1 · Validación en hardware (al llegar el pedido de JLC)

Pedido recibido y medido entero el 22 y el 28-11 (2,4 GHz, FR4 1,6 mm): cupones A y B, Sierpinski, Koch ajustable, J-pole de
Koch, parche, dipolo con coaxial y Yagi recta de 2 directores (el meandro no se pidió). Resultados en
`docs/desarrollo/placas_pedidas_2G4.md`.

- [ ] (en curso: 4,2–4,55 contra la simulación 3D y 4,9–5,0 con fórmulas; el S30 sale +6…9 % sin explicar) **εr real del FR4.** Medir los anillos y líneas de los cupones A y B con el NanoVNA; ajustar εr y tanδ en la
  simulación del cupón (`cupon/simular_anillo.py`) hasta casar las resonancias. Resultado: εr y tanδ por frecuencia
  (868 MHz, 2,4 GHz; 5,8 GHz necesita otro analizador) en `materiales.SUSTRATOS`.
- [x] (11-11, tareas F1.1 y F1.2) **Predicciones escritas** (`docs/desarrollo/medidas/predicciones_2G4.md`) y **herramienta
  `herramientas/comparar_medida.py`** probada con una medida sintética (desviación de 3 % medida como 3,0 %).
- [x] (28-11; queda repetir la Yagi y la J-pole con ferrita y una segunda unidad de cada placa) **Medir las seis antenas** (S11, banda a −10 dB, R/X) con `vna/medir_antena_pc.py` y guardar los `.s1p`.
- [x] (22-12: tabla única de las seis en `placas_pedidas_2G4.md`) **Comparar simulación y medida** tipo por tipo: desviación de frecuencia, de banda y de profundidad de S11.
  Herramienta nueva `herramientas/comparar_medida.py <diseño> <s1p>`: superpone las curvas y da los tres números.
- [ ] (en curso, 22-11: convergencia de la Yagi con 5 pasos de 0,62 a 0,30 mm, que no es monótona con malla gruesa; el Sierpinski es estable a ±0,3 %) **Fijar la malla de referencia**: repetir cada simulación con 2–3 pasos y quedarse con el criterio que más se
  acerque a la medida. Documentarlo como regla de `simulacion.simular`.
- [ ] **Recalibrar** `calibracion_estimaciones.json` con la εr medida y volver a simular los diseños por defecto.
- [ ] (22-12, hecho en parte: el estado está en la galería, la web, el informe y los README; falta la gráfica) **Estado «Medida»** en `problemas.ESTADO` y en la galería, con la gráfica medida frente a simulada visible
  en la pestaña Simulación.
- [ ] (en parte, 28-11: puentes del Koch probados, bajan un 2–3 % cada uno y no el 6,3 % calculado; faltan las marcas y la red en π) **Probar el flujo de ajuste real**: marcas de corte y puentes del Koch ajustable, y la red en π de un
  monopolo, siguiendo el asistente. Apuntar lo que confunda en la interfaz.
- [ ] **Medida de alcance o ganancia relativa** (opcional): dos placas iguales enfrentadas y S21, o RSSI con un
  módulo LoRa/BLE, para comprobar la eficiencia de forma aproximada.

Criterio de salida: frecuencia simulada a ≤ 2 % de la medida en al menos 5 de los 7 tipos, o la causa de la
diferencia identificada. *(22-12: **no se cumple**; 2 de 6 dentro, el Sierpinski y el parche. Las causas de los demás no están identificadas.)*

## Fase 2 · v0.4: consolidar

- [x] (publicado en la 0.3.0–0.5.0) **Subir lo pendiente**: commits locales de PTFE/flex/hélice y del bucle.
- [x] (11-11, F2.2) **Podar la galería**: grupo «Experimental» plegado por defecto con lo que no funciona o es frágil (parches en
  FR4 fuera de 5,8 GHz, Minkowski, circular, ranura en U, apilado, array, COCO, Franklin, Hilbert, flecha it. 3).
  Sigue disponible, pero no es lo primero que ve un usuario nuevo.
- [x] (11-11, F2.3) **Comprobación de malla automática**: opción «Verificar con otra malla» en Simulación (y obligatoria en
  bibanda): repite con el paso ±15 % y avisa si la frecuencia cambia > 2 % o S11 > 3 dB.
- [x] (11-11, F2.4; 5,8 GHz calibrado pero sensible a la malla, 868 MHz sin simular por coste) **Panel calibrado por banda** (`K_MALLA_FINA_PANEL` solo vale a 2,4 GHz; a 5,8 GHz resuena un 17 % baja).
- [x] (11-11, F2.5: medido, ningún punto es robusto; el usuario decidió dejar `multibanda` con el aviso, ver `docs/desarrollo/bibanda_robustez.md`) **Bibanda robusta**: J-pole unida e IFA de dos ramas rediseñadas para que aguanten el cambio de malla, o
  retiradas de la interfaz si no se consigue. El Sierpinski de dos bandas es la referencia.
- [x] (12-11, F2.6; la red va por circuito, no por FDTD) **Bucle**: calibrar el anillo redondo, simular en 0,8 mm y que `ajustar` calcule solo la red en L a partir de
  la Z sin la línea (hoy es un script aparte).
- [ ] **Yagi comercial B**: cerrar el modelo cuando haya cotas con calibre, grosor del FR4 y foto macro.
- [ ] **Segundo pedido a JLC**: 868 MHz (monopolo, Koch, IFA, J-pole recta), Sierpinski de dos bandas, bucle con su
  red, y una antena **integrada en una placa con forma de producto** (ver fase 3) para validar ese flujo.
- [x] (12-11, F2.9; descarga sin probar con GPU visible ni en otra tarjeta) **Instalador con GPU opcional** (SHA-256 fijado) y prueba en otra GPU.
- [x] (12-11, F2.10: `pruebas/test_nucleo.py`, 68 pruebas en 0,3 s) **Deuda**: tests unitarios de `geometria`, `ajuste.redes_l` y `tipos.dimensionar` (hoy solo hay pruebas de
  generación y de interfaz); partir `gui/app.py` por pestañas.

## Fase 3 · v0.5: integración en la PCB de un producto

Es el núcleo de la hoja de ruta. Hoy el programa genera una placa cuya única función es ser antena; aquí pasa a
diseñar la antena **dentro** de otra placa.

- [ ] (F3.1–F3.7, F3.9 y F3.10 hechas el 12-11, algunas en parte; falta F3.8 antenas chip y probar con una placa real) **Modo «antena integrada»**: el usuario da el contorno de su placa (rectángulo con medidas, o importado), la
  esquina o el borde donde va la antena y el tamaño de la zona reservada. El programa elige los tipos que caben
  (IFA, meandro, monopolo, bucle, antena chip) y dimensiona con **la masa real del producto**, no con la mínima.
- [ ] (12-11, F3.6 hecha en parte: falta una placa real del usuario) **Importar una placa de KiCad** (`.kicad_pcb`): leer `Edge.Cuts`, las zonas de masa y las zonas prohibidas;
  mostrarla en la vista y usarla como plano de masa en la simulación.
- [ ] (12-11, F3.3 hecha en parte: `kicad-cli` no aplica la exclusión al rellenar; falta probarla en KiCad con interfaz) **Exportar para integrar**: además de la placa suelta, una **huella con zona de exclusión** (keepout en
  todas las capas bajo el radiador, masa retirada, vías de cosido en el borde de la masa) y el punto de
  alimentación con net, lista para colocar en el diseño del usuario. Guía «cómo pegarla en tu placa».
- [ ] (12-11, F3.4 hecha en parte: «Pad de RF», sin CPWG ni punto de prueba U.FL) **Alimentación desde un chip, no desde un SMA**: línea de 50 Ω (microstrip o CPWG, calculada con el apilado
  elegido) desde un pad de RF hasta la antena, con la red en π junto al chip y punto de prueba U.FL opcional.
- [ ] (12-11, F3.5 hecha en parte: JLC04161H-7628 con IFA integrada; εr 4,4 sin comprobar en la calculadora de JLC) **Apilados de 4 capas de JLC** (JLC04161H-7628 y similares): la microstrip de 50 Ω pasa de 2,9 mm a ~0,35 mm
  porque la masa está a 0,2 mm. Imprescindible para placas de producto.
- [x] (12-11, F3.7; carcasa 3D con tornillos el 21-11) **Entorno**: bloques dieléctricos y metálicos en la simulación (carcasa de plástico, batería, pantalla,
  blindaje, mano). Aviso de cuánto se desplaza la frecuencia con cada uno.
- [ ] (23-12, hecho en programa; falta fabricar y medir una) **Poner la antena desde los Gerber** de una placa ya hecha, con línea de 50 Ω, asistente de problemas y, en el
  escritorio, simulación en la placa real.
- [x] (12-11, F3.10; capítulo 14 del manual) **Reglas de integración** en `consejos`: distancia mínima a la batería y a los blindajes, masa bajo el
  radiador, cosido de vías, por dónde no pasar pistas.
- [ ] **Antenas chip y cerámicas**: tipo nuevo con la huella, la zona libre y la red recomendada por el fabricante
  (Johanson 2450AT, etc.); modelo simplificado para la simulación.
- [x] (12-11, F3.9: «Analizar tolerancias») **Tolerancias de fabricación**: barrido automático de εr ±5 %, grosor ±10 % y sobreataque del cobre; el
  resultado es el margen de banda que sobrevive a la fabricación.

## Fase 4 · v0.6: adaptación y medida

- [ ] (12-11, F4.1 y F4.2 hechas en parte: `z1/z2/z3`, condensadores a masa solo por circuito; la red calculada da −10,3 dB en FDTD frente a −38 dB por circuito) **Red de adaptación para cualquier tipo**: componentes concentrados en la simulación (ya existen para el
  condensador del bucle), valores E24/E96 con sus parásitos y Q reales, y S11 resultante antes de fabricar.
- [ ] (12-11, F4.3 hecha en parte: piezas, banda y peor caso ±5 %; falta una antena real adaptada) **Asistente de adaptación con medida**: de un `.s1p` medido a la red (L, π o T) con valores comerciales,
  sensibilidad a la tolerancia de los componentes y lista de piezas (LCSC).
- [ ] **De-embedding de la línea** en la medida (hoy solo en la simulación).
- [ ] **Más analizadores**: LiteVNA y NanoVNA V2 (hasta 6 GHz), para medir 5,8 GHz.
- [x] (12-11, F4.5: `antenas/informe.py`, botón en Fabricar) **Informe del diseño en PDF**: geometría, S11, diagrama, ganancia, eficiencia, tolerancias y lista de piezas.
- [ ] (12-11, F4.6 hecha en parte: CSV del diagrama; falta el formato de la herramienta de cobertura del usuario) **Exportar el diagrama** 3D y los cortes en formatos de intercambio (CSV, y el formato de antena de
  herramientas de cobertura de radio).

## Fase 5 · v1.0

- [ ] (22-12: seis medidos a 2,4 GHz, tres cubren la banda; a 868 MHz, ninguno) 8–10 tipos **medidos** en 868 MHz y 2,4 GHz, con sus `.s1p` publicados.
- [ ] Al menos **dos antenas integradas en placas de producto** fabricadas y medidas.
- [ ] Traducciones revisadas por hablantes nativos.
- [ ] Manual con un caso completo: «antena para un nodo LoRa de 868 MHz en una placa de 30 × 50 mm».
- [ ] **Biblioteca pública de diseños medidos** (carpeta o repositorio aparte, licencia CC BY-NC de los diseños).

## Ideas a más largo plazo (sin orden)

| Idea | Para qué | Coste |
|---|---|---|
| ◐ **UWB y banda ancha en PCB para RX (0,85–6 GHz)** (23-11, estudiado en la bibliografía; 24-11: `monopolo_uwb` simulado de 2,4 a 8 GHz con `doble_banda.py`, ≤ −8,6 dB, sin llegar a −10 dB en 5–8 GHz; `uwb_cpw` sin simular): (a) `monopolo_uwb` en 50, 90 y 150 mm de altura, midiendo el S11 en 0,5–8 GHz (hoy `barrido.py` solo mira la banda objetivo: hace falta un modo de banda ancha) y comparando f baja = 72/H; (b) monopolo plegado en FR4 de 0,85–6 GHz (S11 < −6 dB) y CPW de 70 × 40 mm de 1,7–6 GHz como referencias a reproducir; (c) Vivaldi antipodal «chopped» (800 MHz–6 GHz, direccional); (d) elíptico y biselado con masa CPW achaflanada; (e) por debajo de 400 MHz no hay PCB razonable (λ = 2 m a 144 MHz): cono-disco impreso en 3D con metal o bucle. FR4 pierde eficiencia por encima de ~2 GHz (tanδ 0,02–0,025): mirar η, no solo S11 | Medio |
| ◐ (16-11: `barrido.py --modo bayes`, GP + EI sobre S11; falta la función objetivo con ganancia y tamaño) Optimizador automático de varios parámetros (S11 + ganancia + tamaño) con GPU | Dejar de barrer a mano | Alto |
| ◐ (23-11: grupo «Solo recepción» y bandas UAT, ADS-B, GPS L5 y GNSS L1; falta modelar el LNA) **Antenas solo de RX** (pedido del usuario, 23-11, «a estudiar luego»): bucles y ferritas activas, antenas de banda ancha tipo UWB/Vivaldi con LNA, receptores de GPS/ADS-B/SDR, direccionales para radiogoniometría | En solo RX no importa la adaptación a 50 Ω ni la potencia: cuenta el factor de ruido y la ganancia/directividad (G/T), así que se pueden aceptar S11 peores y tamaños mucho menores. Estudiar qué tipos del catálogo valen sin adaptar y si hace falta modelar el LNA o la red activa (no es S11 puro) | Medio |
| Antena UWB plana de 50 × 50 mm (2,4–10,5 GHz) como las de Amazon: dos triángulos grandes (bowtie plano) alimentados por línea paralela, valla de vías en el borde y SMA de canto | Banda ancha para NanoVNA, UWB y varias bandas con una sola placa; estudiar si encaja como tipo nuevo (bowtie de borde a borde, `vias`, CPS a SMA) y qué ancho de banda da en FR4 | Medio |
| Parche de GPS de verdad (24-11: `parche_cp`, con dos alimentaciones por borde, no adapta ni da circular en GNSS L1; la espiral con bobina sí da circular en simulación): sonda coaxial con posición variable y razón axial en los resultados | GPS/Iridium con polarización circular | Medio |
| Dipolo bowtie / Sierpinski con alimentación axial (`alimentacion` = 2 en `dipolos.generar_dipolo`): el SMA en el extremo corto de la placa y la microstrip subiendo por el eje sobre el brazo inferior (que hace de masa), para usarlo de pie con el conector abajo | Dipolo vertical sin plano de tierra y con polarización pura. **Aparcada (24-11)**: para vertical con conector abajo ya sirve el monopolo de Sierpinski con masa (medido: +1,0 % en f, −34 dB, ≥ 425 MHz de banda; con versión de dos bandas). Solo compensa si no cabe la masa. Riesgos: el retorno de la línea va por un brazo radiante, la impedancia y el diagrama cambian, y el coaxial por el eje pide ferrita | Medio |
| **Chirptenna Wire** (25-11, spin-off en otro repositorio): planos de antenas de varilla, tubo e hilo (ground plane, dipolo, J-pole, discone, Yagi) con NEC2 en el navegador. Repositorio propio (`sqtactical/Chirptenna-Wire`, público desde el 25-11 con la v0.1.0-alpha; local en `Documentos\Chirptenna-Wire`) con la propuesta de alcance en `docs/PROPUESTA.md` | Radioaficionados que no hacen PCB; no amplía este proyecto | Medio |
| Diplexor impreso 868 MHz / 2,4 GHz | Dos antenas buenas en un solo conector, en vez de una bibanda frágil | Medio |
| Diversidad y MIMO: dos antenas en la misma placa, aislamiento (S21) y correlación | Wi-Fi, LTE | Alto |
| Arrays 2×1, 3×3 y 1×N, con y sin reflector | Más ganancia a medida | Medio |
| ✅ (16–17-11: `forma` bowtie, Sierpinski y U de Koch, `linea_plegada` −28 % de largo; ver `colineal_modular.md`) Colineal con elementos bowtie y colineales acortadas con fractales | Menos largo a 868 MHz | Medio |
| Más antenas modulares como la colineal (CLAUDE.md lección 79): **Yagi con boom** (cada director = un módulo con su trozo de boom), panel por teselas de 2×2 (hay que partir la red de alimentación) y Franklin (solo después de validarla) | Antenas largas que no caben en una placa o salen caras, sobre todo a 868 MHz; más ganancia añadiendo módulos. Sin medir la unión soldada de la colineal, esperar a la fase 1 | Medio |
| ✅ (16-11: `forma` = 1 sirve en una placa y en módulos; sin simular la versión modular) **Colineal modular con elementos bowtie** (o dipolos acortados) | Más banda por módulo; casi gratis: reutiliza `colineal_dipolos` con `modular` = 1 | Bajo |
| **Array alternado de dipolos bowtie con vías** (CLAUDE.md lección 83): (a) **cruzar la línea con dos vías en cada dipolo** (como `colineal_coco`), con los dipolos idénticos (derecho en F.Cu, izquierdo en B.Cu) en vez de cambiar los brazos de cara; eléctricamente equivalente a la `conexion` = 1 actual, así que solo vale para ver si la simetría de las placas importa; (b) **brazos coplanares** (los dos triángulos en F.Cu, uno al vivo y el otro a la masa de B.Cu por una vía que alterna de lado en cada dipolo): dipolo más simétrico respecto al sustrato y B.Cu solo con la masa; cada brazo necesita su hueco para no tocar el vivo. Estudiar solo si la alternada actual (simulaciones `colineal_alt_*_c`) sale mal o con un diagrama asimétrico; (b) es la única que puede cambiar el diagrama o la banda | Comparar con la `conexion` = 1: S11, ganancia, razón axial y simetría del haz | Medio |
| **Antena de cuerda larga para 868 MHz en tramos** (J-pole o monopolo alargado cortado y soldado de canto) | Radiadores de más de 80 mm que no caben cómodos en una placa; sale de dividir una pista, no de repetir celdas | Bajo |
| **Array lineal 1×N de parches o dipolos, una placa por elemento** | Más ganancia a medida con una red de alimentación en árbol (más simple que la teselada del panel) | Medio |
| ✅ (16-11, sin validar) **Antena en diedro / «V»** (`diedro`): dipolo bowtie con los brazos doblados, tres placas soldadas | Haz más ancho o polarización cruzada. Hecho: generador, vista 3D, exportación por placa y simulación con placas giradas (`Antena.placas3d`). Falta medir el efecto del ángulo en el diagrama y modelar la unión soldada | Medio |
| ✅ (16-11, sin validar) **Reflector de esquina de dos placas** (`reflector_esquina`; dipolo bowtie delante, reflector a 90°) | ~10 dBi sin red de alimentación (simulado: D 10,3 dBi, S11 −48 dB a 2,4 GHz). Falta centrar, probar con Yagi pequeña delante y medir | Medio |
| ✅ (16-11, sin validar) Hélice de modo normal en flex (`helice_normal`); falta la **Yagi plana de una capa en flex** | Sacar partido al flex. La hélice se simula como hilo (`Antena.hilos3d`), simulada a 2,4 GHz sin centrar (−6,4 dB) | Bajo |
| ◐ (28-11) Hélice cuadrifilar (`helice_cuadrifilar`): hecha la geometría, la vista 3D, la tira de flex y la **red de alimentación** (híbrido de 90° + red L de cada dipolo, `herramientas/red_cuadrifilar.py`, D 32 mm y ¼ de vuelta: eficiencia 0,71 → 0,96); **falta simularla desde la interfaz, el flex con su dieléctrico, los componentes en la placa y medirla** (hoy solo con `herramientas/helice_flex.py`, dos puertos) | GPS en flex | Alto |
| Bandas nuevas: 433 MHz, LTE-M/NB-IoT (700–960 MHz), UWB (6–8 GHz) | Más productos | Medio |
| ◐ (02-12: `bobina_nfc`, calculada, sin simular ni medir) Antenas para NFC (bobinas de 13,56 MHz con su sintonía) | Otro uso muy pedido en PCB | Medio |
| Importar una antena desde Gerber o DXF y simularla | Analizar antenas de terceros | Medio |
| Estimación de SAR y de potencia radiada frente a los límites (ETSI, FCC) | Certificación | Alto |
| Complemento para KiCad (botón «insertar antena») | Integración directa | Alto |
| Simulación en Linux y macOS | Más usuarios | Medio |
| Simulación en la nube o en el navegador para la versión web | Web lite con resultados | Alto |

## Lo que no se va a hacer por ahora

- Más tipos fractales por el mero hecho de serlo: Koch no acorta a 868 MHz e Hilbert no adapta; el único fractal
  con una ventaja clara es el Sierpinski de dos bandas.
- Forzar los parches en FR4 fuera de 5,8 GHz: los limita la pérdida del material, no el diseño.
- Añadir más tipos antes de cerrar la fase 1. Las excepciones de noviembre y diciembre ya suman unos 35 tipos sin medir.
