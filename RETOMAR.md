# Chirptenna · estado y siguientes pasos (24-11-2026)

Nota de traspaso entre sesiones: qué hay hecho, qué falta y en qué orden. Lo estable (estructura, cómo se ejecuta,
reglas y lecciones aprendidas) está en [`CLAUDE.md`](CLAUDE.md); el plan por fases, en [`ROADMAP.md`](ROADMAP.md); lo
publicado en cada versión, en [`CHANGELOG.md`](CHANGELOG.md). El diario antiguo, incluido el estado de esta nota hasta el
23-11, está en [`docs/desarrollo/historial.md`](docs/desarrollo/historial.md).

## Estado

- **Tipos de RFLab (09/10-12, sin commitear)**: 13 tipos nuevos (parches con sonda en `antenas/parches_directos.py`, `ranura_anular`, `ila`, `mifa`,
  `monopolo_bibanda`), simulados en FR4 a 2,4 GHz; estudio y tabla de resultados en `docs/desarrollo/rflab_estudio.md`. Funcionan: sonda, disco,
  CP truncado (RHCP, AR 2,7 dB), casi cuadrado (AR 3,3 dB), triangular, E, ILA, MIFA. No: U y ranura anular. Parciales: gap (η 37 %, haz inclinado),
  λ/4 con vías (−9,6 dB, resonancia 8 % alta: recentrar) y bibanda (banda alta de 5,4 GHz sin comprobar). Estados, README, traducciones y
  `ESTADO_REAL.md` al día; pytest verde. `herramientas/barrido.py` tiene `--ar-max` y `--eta-min` (penalizaciones del modo bayes). Pendiente:
  resultado de la quasi-Yagi recta en cola (`RF5_yagi_koch`), `comprobar_tipos.py` completo, array lineal 1×N con red corporativa y, sobre todo, medir.
- **Versiones.** Publicada: **v0.7.0-alpha** (10-12, pre-release en GitHub, CI verde en `lock` y `rangos`; web lite
  publicada a mano con `web.yml`). Novedades: 13 tipos de parche y antena de RFLab (`parches_directos.py`, lección 99;
  no funcionan parche U y ranura anular; quasi-Yagi recta mejor −7,3 dB, λ/4 con vías y gap «pendiente»), RFID, superdirectivas,
  J-pole optimizada por iteración y hélice cuadrifilar RX; todo simulado, nada medido. `comprobar_tipos` 202/202. **Al añadir un
  módulo que importe el núcleo, ponerlo en `construir_web.NUCLEO`** (la 0.7.0 falló la primera CI por `parches_directos` y `rfid`).
  Antes: v0.6.0-alpha (25-11), v0.5.0-alpha (17-11).
- **Chirptenna Wire** (25-11): spin-off para planos de antenas de varilla con NEC2, en su propio repositorio local
  `Documentos\Chirptenna-Wire` y en GitHub `sqtactical/Chirptenna-Wire`, **público desde el 25-11 con la release
  v0.1.0-alpha** (dipolo y J-pole simulados, sin medir; fase 1 y hoja de ruta W1–W5 en su `ROADMAP.md`). No se desarrolla
  aquí.
- **Medidas reales (22-11, NanoVNA, calibración `completa_50k_2700M`)**: detalle en
  [`docs/desarrollo/placas_pedidas_2G4.md`](docs/desarrollo/placas_pedidas_2G4.md).
  - Cupones A y B: stub S80 repetible (0,03 %); S30 sale un +6 % sobre la simulación; εr del FR4 entre 4,5 y 5,0, sin
    cerrar. **Placa B entera simulada el 24-11** (tras corregir una ranura de masa en el modelo de `simular_placa_B.py`, que
    sigue sin commitear en `cupon/`): los vecinos suben el S30 solo un +2,1 % y el S80 un +0,2 %; la razón S30/S80 no casa
    en ningún modelo, así que la sospecha pasa al cuerpo del SMA. Detalle en
    `docs/desarrollo/medidas/resultados_stubs_cupon_B.md`.
  - Yagi de 2 directores (Y54): 2534 MHz, +3,6 % sobre lo simulado, −12,1 dB, banda de 88 MHz frente a 166 simulados.
    La simulación de la Yagi depende de la malla (~3 %); falta medirla con ferrita en el cable.
  - Monopolo de Sierpinski (Y56): 2502 MHz, +1,0 %, −34 dB, banda ≥ 425 MHz. Es el tipo mejor validado.
  - **Sin medir**: parche (Y55), Koch ajustable (Y57), J-pole de Koch (Y58) y dipolo con coaxial (Y59). Ningún tipo
    nuevo desde el 23-11 se ha medido.
  - **J-pole de Koch (Y58), optimizada en simulación el 28-11** (`herramientas/optimizar_jpole_koch.py`, `comparar_jpole_recta_koch.py`,
    `estudio_hueco_jpole_koch.py`): pista 2,0 mm, hueco 1,18 mm, toma 0,418, radiador ×1,044, adaptador ×1,0875 dan −12 a
    −14 dB entre mallas de 0,25–0,7 mm y con un cable de 8 cm (la enviada a JLC, −2 a −7 dB). Sin fabricar ni medir; el usuario
    prefiere no esperar a JLC (opción: hacerla a mano). Detalle en `placas_pedidas_2G4.md`.
    **Segunda ronda (29-11, `--iteracion N`, `--tipo jpole`, `--refino 1|2`)**: óptimo por iteración, −18,7 a −21,5 dB
    (it. 3: pista 1,705, hueco 3,27, toma 0,135, radiador ×1,046, adaptador ×0,973, placa 16 × 56 mm; it. 2: pista 2,0,
    hueco 3,0, toma 0,38). Verificados con 4 mallas y cable: it. 2 y 3 robustas; la recta y la it. 1 pierden la banda con
    malla de 0,7 mm (aclarado el 30-11: la resonancia baja con la malla gruesa; con ≤ 0,25 mm caen en banda). Siguiente:
    elegir con el usuario qué fabricar o hacer a mano (it. 3 o 2; cotas en `placas_pedidas_2G4.md`).
  - **Cantenna de Chirptenna Wire contrastada con openEMS (1-12, `herramientas/cantenna_openems.py`, GPU, sin conector ni agujero de
    pared, malla de 1,5 mm dentro de la lata)**: con las cotas del ejemplo de Wire a 2441,75 MHz (lata 83,5 × 181,6 mm, sonda 27,9 mm a
    64,4 mm del fondo): **con malla de 1,0 mm coincide** (Z = 47,6 + j4,2 Ω, S11 −26,1 dB a 2441 MHz, mínimo −28,1 dB a 2424 MHz, banda
    a −10 dB de 2312 a 2706 MHz; Wire/NEC: 55,7 − j3,4 Ω, −24 dB). **El desacuerdo inicial era de malla**: con 1,5 mm sale 16,7 + j59,8 Ω
    (−2,3 dB) y con 2,5 mm −j530 Ω (no resuelve la sonda de 2 mm ni el hueco del puerto): la cantenna necesita ≤ 1 mm en la sonda
    (`CANTENNA_PASO=1.0`, 6,4 M celdas, 25 min en GPU, 400 000 pasos bastan para Z). Falta: la ganancia (la NF2FF necesita ≥ 1,2 M pasos
    y escribe > 10 GB: llenó el disco C: el 1-12; con `CANTENNA_SIN_NF2FF=1` solo S11 y Z) y comprobar con 0,75 mm que 1,0 mm ya converge (**hecho el 1-12**: 48,6 + j3,4 Ω, S11 −28,5 dB, mínimo −32,1 dB a 2428 MHz, banda 2312–2712 MHz; 13 M celdas, 59 min).
    **Ganancia (1-12, malla 1,0 mm, `CreateNF2FFBox(frequency=[F0])`: registro en frecuencia, megas en vez de 11 GB)**: directividad **8,1 dBi**
    en el eje (θ 0°, boca abierta), η 1,05 (>1 por 700 000 pasos sin apagar del todo: la ganancia es ≈ la directividad, ~8,1 dBi,
    porque la lata es PEC sin pérdidas) frente a **6,9 dBi de NEC2**: openEMS da ~1,2 dB más. La malla de hilos de λ/8 de Wire deja
    escapar campo por la pared y le quita directividad: tomar 6,9 como cota baja. Sin medir. La cantenna sigue «Simulado» (dos motores
    coinciden en Z; difieren 1,2 dB en ganancia).
- **Cupón C en standby (23-11, por decisión del usuario)**: no se pide ni se toca. `cupon/generar_cupon.py C` ya genera
  stubs S25/S43/S59/S86 y los lanzadores LANZ_A/LANZ_C (DRC limpio). Cambios en `cupon/` **sin commitear a propósito**.
- **Catálogo**: 45 tipos (miniaturas en `antenas/miniaturas/`), estados en `antenas/problemas.py` y
  [`docs/ESTADO_REAL.md`](docs/ESTADO_REAL.md) (generado). Novedades de la 0.6.0:
  - Planares (`antenas/planares.py`, 23–24-11): dipolo plegado (−16,4 dB) y log-periódica (−22,7 dB) validados en
    simulación; ranura optimizada −28,6 dB (η 73 %); **espiral** grande (radio 28 mm a 2,44 GHz) con bobina serie de
    3,5 nH aplicada por circuito: Z 42,9 − j2,1 Ω, banda −10 dB 1677–3036 MHz, razón axial 1,5 dB (la bobina no está
    comprobada con FDTD ni medida). No funcionan: Moxon (R 15–25 Ω, ni con `z_transformador`), torniquete (razón axial
    12 dB: necesita retardo real), `array_serie` (−3,5 a −7,2 dB). `antena_siw` adapta a 2,4 GHz pero η 12 %
    (aparcada). `monopolo_uwb`: −18 dB a 2,4 GHz y, en banda ancha (24-11, `salidas/_barridos/DB_monopolo_uwb`),
    ≤ −8,6 dB de 2,4 a 8 GHz sin llegar a −10 dB en 5–8 GHz. `parche_cp` no adapta (2,4 GHz −1,2 dB; GNSS L1 centrado
    −5,4 dB, η 26 %, razón axial 10 dB; `NUEVO_parche_cp_GNSSL1`). Sin simular: `uwb_cpw` (necesita puerto coplanar).
  - Bandas de recepción (UAT 978, ADS-B, GPS L5, GNSS L1) y grupo «Solo recepción» en la galería; el bowtie va mejor en
    todas (−19 a −28 dB).
  - `yagi_bibanda` simulada el 24-11 (`salidas/_barridos/DB_yagi_bibanda`, 9 variantes): 5,8 GHz adapta (−10,5 a
    −20,5 dB) pero 2,4 GHz no (−1,7 dB): el tramo de línea hasta el dipolo alto hace de stub sobre el bajo; hace falta
    otra topología (dipolo alto antes que el bajo, o una trampa). **Sin simular**: `yagi_cruz` (dos placas encajadas por
    una ranura, dos puertos; `info['sin_simulacion']`: el simulador solo admite un puerto).
  - Carcasa 3D (STL, simulación con carcasa, efecto de los tornillos), medida de plásticos con el cupón C y conexión
    con Chirptenna VNA (`.s1p` simulado): en la 0.6.0, sin probar con una carcasa impresa ni un plástico medido.
- **Integración (fase 3, 12-11)**: hecho casi todo en parte (antena integrada, importar `.kicad_pcb`, huella con
  exclusión, pad de RF, 4 capas, entorno, tolerancias, informe PDF, CSV del diagrama). Falta probarlo con una placa
  real del usuario y en KiCad con interfaz; F3.8 (antena chip) bloqueada sin hoja de datos.
- **Pruebas**: 323 en `pruebas/` (pytest, sin openEMS); i18n en/fr/de 1686/1686; `comprobar_tipos.py` y
  `prueba_interfaz.py` en la CI; `prueba_web.py` solo en la CI (en local falta Playwright).
- **GPU**: parada desde el 24-11 a las 22:53. Sin cola pendiente (las colas antiguas de `salidas/_cola` y
  `%LOCALAPPDATA%\antenas\cola` están abandonadas; la entrada colgada `0008_array_parches` se borró el 24-11).
  `mantener_despierto.ps1` no detecta `doble_banda.py` (se cierra a los 10 min): con esa herramienta, pedir otra forma
  de mantener el equipo despierto.

## Siguientes pasos

1. **Release 0.7.0-alpha**: hecha el 10-12 (la 0.6.0, el 25-11).
   **Pendiente (12-12): revisar `monopolo_bibanda`.** Simulado con `doble_banda.py` (`RF7_bibanda`, 9 puntos de `alto` ×
   `razon_bandas`): banda baja −10,3 a −10,9 dB (`alto` 22,99 mm), banda alta 5,15–5,85 GHz solo −3 dB (resuena hacia 7 GHz y
   `razon_bandas` casi no la mueve). Hay que rediseñar la tira alta antes de anunciarlo como bibanda.
   **Gap en PTFE (14-12)**: la η mala era del FR4. Búsqueda bayesiana `RF10_gap_ptfe_bayes` (15 puntos) → largo 36,34, parásito 0,967, hueco 2,305, sonda 9,29:
   −15,5 dB (malla 0,155), −11,4 (0,13) y −12,3 (0,18), resonancia ±0,7 %, banda 2409–2481, 8,1 dBi, η 93 %, haz a 15°. Ya en `DISENOS_SIMULADOS` (PTFE ZYF265D) y «validada».
   Quasi-Yagi recta: el −13 dB de RF7 no aguantó la malla (−3,2 y −3,9 dB con 0,108 y 0,146 mm): sigue «pendiente», sin registrar. λ/4 con vías en PTFE: η 88 %, sin adaptar (−2 dB).
2. **Fase 1 (medir)**: medir Y55, Y57, Y58 y Y59; repetir la Yagi con ferrita; comparar con
   `herramientas/comparar_medida.py`; cerrar la εr del FR4 (stubs + Sierpinski apuntan a 4,2–4,6); después recalibrar
   `calibracion_estimaciones.json` y crear el estado «Medida» (ROADMAP fase 1).
3. **Lo que queda de simulación**: rediseñar la topología de `yagi_bibanda` (lo simulado el 24-11 no da la banda baja);
   `yagi_cruz` y `uwb_cpw` necesitan cambios en el simulador (dos puertos, puerto coplanar); afinar el hueco del
   `monopolo_uwb` para bajar de −10 dB en 5–8 GHz; calibrar las `K_*` de `planares.py`. La bobina de la espiral en FDTD
   choca con la lección 77 (L pequeñas inestables): seguir por circuito hasta medirla.
4. **Medidas en los textos (hecho el 24-11)**: interfaz, web, LÉEME del zip, `MANUAL`, `CONTRIBUTING` y README ya dicen
   «casi todo validado solo en simulación» y citan las medidas. Al medir más placas, actualizar esas frases, la tabla
   «Problemas conocidos» de los README y `docs/desarrollo/placas_pedidas_2G4.md`.
4b. **Superdirectivas (cerradas el 07-12, todo en simulación, sin medir)**: validadas `superdirectiva` (X > 0, haz −y), `yagi_supergain` (2,4 GHz, 868 MHz; a 5,8 GHz el haz sale atrás),
   `huygens_planar` (solo bucle parásito) y `array_superdirectivo` (solo con reflector; 4 dipolos en PTFE de 1,52 mm: −20,6 dB, 11,8 dBi, η 97 %); «no funciona»: `bucles_superdirectivos`,
   el «Egyptian axe» y el array en el plano. Dipolo de bigotes con los valores de VBIG5. Detalle y trampas (óptimo dependiente de la malla, caché de 28 GB) en la lección 98 de `CLAUDE.md`.
   Pendiente: mirar el S11 del array en toda la banda y comprobar con malla fina si el haz inclinado ~20° es físico; las `K_*` siguen sin calibrar; ajustar los defaults a otras bandas.
5. **Capturas del README**: rehechas el 24-11 (`capturas_readme.py --lanzador herramientas/lanzar_app_claude.py`).
6. Otras ideas y tareas sin fecha: ROADMAP («Ideas a más largo plazo» y fases 2–5).

## Cómo ejecutar

```
%LOCALAPPDATA%\antenas\venv\Scripts\python.exe gui/app.py                    # interfaz en http://localhost:8080
%LOCALAPPDATA%\antenas\venv\Scripts\python.exe herramientas/comprobar_tipos.py   # antes de cada release
```

Instalar o recrear el entorno: `instalar.bat` (guía en [`INSTALAR.md`](INSTALAR.md)). Para una release:
1. Subir `antenas.__version__`.
2. Añadir una sección al CHANGELOG.
3. Pasar `comprobar_tipos.py`.
4. `gh release create vX.Y.Z-alpha --prerelease`.
5. `gh workflow run web.yml --ref main`: el flujo que lanza la release falla siempre («Tag … is not allowed to deploy to
   github-pages»: el entorno solo acepta `main`), así que la web se publica a mano. Si la CI falla al descargar KiCad
   (504 de GitHub), relanzar con `gh run rerun <id> --failed`.

## Minkowski y parche en U en PTFE (18-12)

Todo en PTFE ZYF265D 1,52 mm a 2,4 GHz, búsquedas bayesianas (`salidas/_barridos/RF13`–`RF17`). **Minkowski** (RF13, RF14; 60 puntos): mejor −3,4 dB de peor S11 (−4,2 en el objetivo), η 89 %, 6,5 dBi; el optimizador baja la profundidad del fractal al mínimo (parche casi liso): no adapta. **Parche en U** (RF15–RF17; 100 puntos): mejor −4,8 dB (−8,1 en el objetivo), η 92 %, 6,5 dBi, largo 34,3, ancho 37,1, ranura 2,7, U 0,204, sonda 8,6; estrechar la U ayudó solo en el objetivo. Los dos se quedan como no adaptados (`problemas.py`, README, ESTADO_REAL). Sin push: el commit 4611447 y estos cambios siguen locales hasta la 0.7.1.
