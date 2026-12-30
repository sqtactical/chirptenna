# Chirptenna: generador de antenas fractales para PCB

Objetivo final: un programa que genere antenas (fractales) impresas en PCB para una
frecuencia objetivo. Las ajusta simulando con openEMS, exporta a KiCad/DXF/Gerber y tiene
interfaz gráfica. Antes de eso se valida el simulador y se mide la εr real del FR4 con un
NanoVNA, para que las simulaciones coincidan con las placas fabricadas.

**Estado actual y siguientes pasos: leer `RETOMAR.md` al empezar.** Es la nota de traspaso
entre sesiones: mantenla al día cuando se avance o cambie el plan. Este archivo recoge lo
estable: cómo está montado, cómo se ejecuta y las reglas. **El plan a medio plazo está en
`ROADMAP.md`** (fases, con casillas): el rumbo es integrar antenas en la PCB de un producto real
y no se añaden tipos nuevos hasta medir las placas (fase 1). Al terminar una tarea de ahí,
márcala; si el usuario no pide otra cosa, lo siguiente sale de la primera fase sin cerrar.
Cada tarea (F1.1, F2.3…) tiene sus pasos, pruebas y criterio de «hecho» en
`docs/desarrollo/roadmap/` (**leer antes `00_como_trabajar.md`**); las guías citan funciones y
archivos del 11-11: si algo ya no existe, buscarlo antes de inventarlo.

**Mantenimiento**: al terminar una tarea, actualiza este archivo con lo que haya cambiado o
se haya aprendido, y `RETOMAR.md` con el estado. Hazlo de forma concisa y sin duplicar
entre los dos. Un hook `Stop` (`.claude/settings.json` →
`.claude/hooks/recordar_claude_md.ps1`) lo recuerda una vez por tanda de cambios cuando hay
archivos modificados después de la última revisión. La marca de esa revisión es
`.claude/ultima_revision_claude_md`.

## Entorno (Windows)

- Python: `%LOCALAPPDATA%\antenas\venv\Scripts\python.exe`. Está fuera del proyecto a
  propósito: la ruta de OneDrive o de la sesión supera los 260 caracteres de Windows y
  fallan las DLL de shapely. **No crear un `.venv` en la raíz.**
- openEMS v0.37.0 (MSVC) en `%LOCALAPPDATA%\Programs\openEMS\openEMS`, con las wheels
  `openems-0.37.0` y `csxcad-0.7.0`. Se instalan con
  `pip install --no-index --find-links %LOCALAPPDATA%\Programs\openEMS\openEMS\python openEMS`.
- Dependencias en `requirements.txt` (numpy, h5py, matplotlib, pyserial, gerbonara, shapely,
  nicegui, plotly, ezdxf; rango probado `>=actual,<siguiente mayor`) + openEMS desde sus wheels. El instalador usa
  `requirements-lock.txt` (versiones exactas, `pip freeze` del venv sin openEMS/CSXCAD): **regenerarlo al subir
  una dependencia** y ajustar el mínimo del rango. Comandos en `RETOMAR.md`.
- Pruebas unitarias: `python -m pytest pruebas` (0,3 s, sin openEMS; pytest en `requirements-dev.txt`, no en el lock). En la sesión
  de Claude el pip del venv falla (lección 49): `pip install pytest --target <carpeta>` con el Python del sistema y `PYTHONPATH`.
- CI (`.github/workflows/comprobar.yml`, Windows, en cada push/PR y los lunes): ejecuta `instalar.ps1`, pytest, instala
  KiCad con choco, pasa `comprobar_tipos.py` y `herramientas/prueba_interfaz.py` (arranca la interfaz con una
  biblioteca temporal y abre cada pestaña en claro y oscuro). Dos variantes: `lock` y `rangos` (lo más nuevo que
  permiten los rangos; si solo falla esta, ha salido una versión de un paquete que rompe algo). No simula.
- KiCad 10.0.1: `C:\Program Files\KiCad\10.0\bin\kicad-cli.exe` (Gerber, taladros, DRC, SVG). **La CI instala el más
  nuevo de choco (10.0.8 el 24-11) y su DRC es más estricto**: el 10.0.1 no veía un pad a 0,15 mm de un taladro sin
  metalizar (`hole_clearance`, espiral y torniquete). Un `comprobar_tipos` limpio en local no basta: mirar la CI. `exportar` busca
  la versión más nueva en `Program Files\KiCad\*` (o `KICAD_CLI`, o el PATH); también hay una 9.0 instalada.
- Instalador para usuarios (`instalar.bat` → `instalar/instalar.ps1`, guía en `INSTALAR.md` / `INSTALL.en.md`):
  Python 3.14 de python.org (firma comprobada), openEMS 0.37 de GitHub (SHA-256 fijado), venv, paquetes, KiCad
  (solo avisa), **motor de GPU opcional** (si `nvidia-smi` ve una GPU con compute capability 7.5/8.0/8.6/8.9/12.0: zip de la
  release v0.2.0-alpha, SHA-256 fijado, en `%LOCALAPPDATA%\Programs\gpu-build`; `-SinGPU` lo salta), acceso directo a `iniciar.bat`. Idempotente; `-Comprobar` solo informa. El `.ps1` va en UTF-8
  **con BOM** y CRLF (PowerShell 5.1; `.gitattributes`). Probado desde cero con `LOCALAPPDATA` temporal y
  `-Python` (4 min). Si cambian las versiones de Python u openEMS, actualizar URL y SHA-256 del script.
- Los scripts de `fase0/`, `vna/`, `cupon/`, `placa_sim/` se ejecutan desde su propia carpeta
  (importan módulos hermanos). El paquete `antenas/` se usa desde la raíz (`gui/app.py` añade la
  raíz a `sys.path`). Interfaz: `python gui/app.py` → http://localhost:8080
  (`.claude/launch.json`: "generador-antenas"). Escucha solo en 127.0.0.1 (NiceGUI usa 0.0.0.0 por defecto y
  dejaba la interfaz abierta a la red local); `CHIRPTENNA_HOST=0.0.0.0` la abre a propósito.
  `.claude/launch.json` y `.claude/settings.json` son locales (rutas de este ordenador) y no van al repositorio.
- Está en OneDrive y en el repositorio git **público** https://github.com/sqtactical/chirptenna
  (rama `main`). git y gh son portables: `%LOCALAPPDATA%\Programs\MinGit\cmd\git.exe` y
  `%LOCALAPPDATA%\Programs\gh\bin\gh.exe` (no están en el PATH; para gh, `GH_CONFIG_DIR` =
  `%LOCALAPPDATA%\Programs\gh\config`). Commits con el correo noreply de GitHub, nunca el personal. Documentación pública: `README.md`
  (castellano) y `README.en.md` (inglés); licencias: `LICENSE` (código, AGPL-3.0 desde el 04-11; la v0.1.0-alpha salió con GPL-3.0) y `LICENSE-DISENOS.md`
  (diseños publicados, CC BY-NC 4.0). El `.gitignore` deja fuera `salidas/`, `placas/` (Gerber de
  terceros), los cupones generados y **cualquier Gerber**: el repositorio es el generador, no sus salidas.
  Al cambiar tipos o su estado, ejecutar `herramientas/estado_real.py`: escribe `docs/ESTADO_REAL.md` y la tabla de tipos de los dos README (entre `<!-- tipos:inicio` y
  `tipos:fin`; **no editarla a mano**, una prueba lo comprueba). La tabla «Qué está medido» y la de problemas conocidos sí son a mano. `MANUAL.md` (manual de uso,
  solo en castellano) cita los textos de la interfaz y los valores por defecto del ajuste (`antenas/ajuste.py`):
  **actualizarlo al cambiar etiquetas, pestañas o el asistente**; sus ejemplos de red en π salen de `ajuste.redes_l`.
  `INSTALAR.md` e `INSTALL.en.md` van en paralelo (mismos apartados). Los README llevan arriba lo visual y las tablas largas en `<details>`; sus
  capturas salen de `herramientas/capturas_readme.py --portada` (`docs/capturas/portada/<es|en>/`, web y PC) y la gráfica de medidas de `herramientas/grafica_medidas.py` (lee `vna/medidas/`, local). El logo tiene variante para tema oscuro.
- `code-review-graph` (en el Python 3.14 del sistema): grafo de código en `%LOCALAPPDATA%\antenas\crg`
  (`build --repo . --data-dir …`; para consultarlo, `CRG_DATA_DIR` con esa ruta). La carpeta vacía
  `.code-review-graph/` de la raíz es solo su marcador de proyecto.

## Estructura

| Carpeta | Contenido |
|---|---|
| `fase0/` | Validación de openEMS. `comun.py` tiene utilidades (síntesis microstrip, de-embedding, centro de banda −10 dB, cruce de reactancia, guardar JSON/PNG). Contiene `test_dipolo.py [refinado]` y `test_monopolo.py [refinado]`. Las salidas van a `fase0/resultados/` |
| `vna/` | Control del NanoVNA y medidas (detalle abajo). Las salidas van a `vna/medidas/` (`.s1p` + `.json` + `.png`) y a `vna/calibraciones/`, que son **locales** (fuera del repositorio: cada usuario hace las suyas) |
| `docs/` | `logo/`, `capturas/` (las del README: Edge sin ventana contra `gui/app.py --puerto 8091 --disenos <biblioteca de demo>` y la URL `/?diseno=…&pestana=…&tema=claro`) y `desarrollo/historial.md` (diario antiguo de RETOMAR) |
| `analisis/` | `analizar_placas.py` busca en los Gerber de EasyEDA pistas aptas para medir εr. `pines.py` lista los pines de componentes desde `FlyingProbeTesting.json`. `ver_aptas.py` filtra `resumen.json` |
| `antenas/` | **Paquete del generador (Fase 1).** `geometria` (sistemas L: Koch, Minkowski; Hilbert; Sierpinski; meandro; isla de Minkowski hacia dentro; `sin_agujeros`), `materiales` (sustratos JLC FR4/RO4350B, síntesis microstrip), `modelo` (`Antena`: capas F.Cu/B.Cu, radiador, contorno, puerto, zona libre, info, vías, taladros, reflector), `tipos` (catálogo `CATALOGO`, `generar`, `estimar_f`, `dimensionar`), `directivas` (quasi-Yagi de Koch, Yagi de doble cara con boom, arrays de parches 2×2/4×4 y panel de dipolos 2×2/4×4 sobre reflector), `fabricacion` (reglas JLC), `problemas` (problemas conocidos por tipo y opción, que la interfaz muestra bajo el tipo y en Fabricar; **mantenerlo al día junto con la tabla «Problemas conocidos» de los dos README** cuando una simulación o medida cambie el estado de un tipo), `ancho_banda` (estimación −10 dB), `consejos` (recomendaciones), `simulacion` (modelo openEMS de cualquier `Antena`, `simular`, `ajustar` por secante; caché en `%TEMP%\antenas_sim\<hash>`), `simular_cli` (proceso aparte: `python -m antenas.simular_cli trabajo.json` → `resultado.json` + `datos.npz`; `motor` = openems/matlab/ambos), `simular_matlab` (segundo motor: método de momentos de la Antenna Toolbox; lección 81), `graficas` (Plotly: S11, ROE, Smith con la banda y el objetivo marcados, cortes polares, 3D con la placa dentro —contorno, cobre, reflector, ejes y dirección del máximo, en las coordenadas de la simulación—; la interfaz rehace la antena desde los parámetros del `resultado.json`), `jpole` (J-pole y J-pole de Koch, sin masa, puerto coaxial), `dipolos` (dipolo recto/Koch con SMA y balun impreso o coaxial al centro; colineal COCO: tramos λg/2 de dos tiras superpuestas que se cruzan con 2 vías en cada unión; colineal Franklin: λ/4 sobre masa + elementos λ/2 con horquillas λ/4 alternas), `ajuste` (red en π, marcas de corte, tramos con puentes, asistente con `.s1p`, redes L con valores E24), `tipos_base` (`Parametro`), `validar_lote` (`python -m antenas.validar_lote <salida> [--malla adaptada] [--paralelo 2] [--hilos 6]`: simula y ajusta varios tipos, seguidos o N a la vez; `ANTENAS_HILOS` limita los hilos de openEMS), `comparar_mallas` (malla uniforme frente a adaptada sobre un lote), `conector` (parámetro `conector`: SMA de canto o IPEX/U.FL encima de la placa; con IPEX la línea arranca en su pad central y el puerto de la simulación va ahí; fija la masa y el ancho mínimos de los monopolos), `exportar` (placa/huella KiCad, Gerber, DRC, DXF; con reflector, segunda placa `<nombre>_reflector`), `vista` (PNG y Plotly) |
| `antenas/integracion.py` | Antena integrada (F3.1): `integrada` = 1 en ifa/monopolo recto/Koch/meandro. `tipos._generar_monopolo` pide a `integracion.geometria` el contorno, la masa (placa − zona de antena) y la zona libre; `tipos.largo_masa_monopolo(p, le, clave)` da `placa_y − zona` como largo de masa en la estimación. Con `integrada` la interfaz oculta `masa`, `ancho_placa`, `largo_masa`, `contorno` y `margen_borde` (`presentacion.parametros_visibles`) |
| `antenas/sexp.py`, `antenas/importar_kicad.py` | Importar una placa `.kicad_pcb` (F3.6): `importar_kicad.placa(ruta)` / `leer_texto` → contorno (Edge.Cuts: líneas, arcos de 3 puntos, rect, círculo, poly, también en huellas), cobre por capa (zonas rellenas, pistas, vías, pads con forma), taladros y grosor, en el sistema del modelo (y arriba, esquina inferior izquierda en 0,0). `a_dato`/`girar_dato`/`desde_dato` lo guardan como WKT en `parametros['placa_importada']` (NO es un `Parametro`: `integracion.placa(p)` da el ancho y el alto de ahí y `integracion.geometria` pone la antena en el borde superior; el cobre importado es la masa con huecos < 1 mm cerrados y el de la zona de antena avisa). Botón «Importar la placa de tu producto» en el modo integrado de la interfaz de escritorio (no en la web) |
| `antenas/gerber.py`, `integrar.py`, `integrar_api.py`, `simular_integrada.py` | **Antena en una placa ajena desde sus Gerber** (23-12, experimental). `gerber`: lector RS-274X/X2 y Excellon propio (sin dependencias: corre en Pyodide) y `anadir`, que solo añade órdenes al final del fichero original. `integrar`: `cargar(zip)` → redes por continuidad (y nombres X2 o `FlyingProbeTesting.json`), `calcular(pl, opciones)` → sitio, zona, línea coplanar de 50 Ω, vías, red en π y `diagnostico` (`nivel` grave/aviso/info/ok, `solucion`, `donde`), `exportar` (relee lo exportado y no entrega nada con un grave). `integrar_api`: la misma API JSON para la web y el escritorio. `simular_integrada`: subproceso openEMS con la masa real, ajuste por secante y comparación con la masa entera. Página única: `web/integrar.html` + `integrar.js` (`data-modo` web o escritorio); en el escritorio la sirve `gui/integrar_web.py` en `/integrar/` (cabecera `X-Chirptenna` contra CSRF). Placa sintética de prueba: `python -m pruebas.placa_gerber salida.zip [2\|4]` |
| `antenas/informe.py` | Informe PDF (F4.5): `generar(...)` con matplotlib `PdfPages` (A4, paginación propia en `_Pagina`: el texto largo salta de página, nunca se corta); portada con la vista, parámetros visibles, problemas, consejos y, con `resultado.json` + `datos.npz` (`biblioteca.leer_simulacion`), S11, ROE, Smith, cortes polares y los bloques de tolerancias, entorno y red. Texto nuevo con `tr`. `herramientas/prueba_informe.py [carpeta_sim]` lo genera en los 4 idiomas |
| `antenas/entorno.py` | Entorno de la simulación (F3.7): `Antena.entorno` (bloques `dielectrico`/`metal`), predefinidos `carcasa`/`bateria`/`mano` y `simulacion.efecto_entorno`. **Un bloque nuevo añade líneas de malla y mueve la frecuencia ~2 % por sí solo**: el efecto se mide comparando con el mismo bloque convertido en aire (`entorno.neutro`), nunca con la antena sola |
| `gui/` | `app.py`: interfaz NiceGUI por fases: barra fija (nombre, tipo, banda, guardar) y pestañas **Elegir antena** (galería por grupos de uso con miniatura, resumen y estado; es la de entrada) / Diseño / Simulación / Fabricar / Medir (asistente del NanoVNA) / Mis diseños. El selector de tipo muestra resumen y estado con slots de Quasar (etiqueta «nombre\|resumen\|estado\|comentario»). En Diseño solo los parámetros **básicos**; el resto bajo «Ajustes avanzados» (`ui.expansion`); cada parámetro lleva un botón «?» con su ayuda en un `ui.menu` (burbuja al pinchar). Galería, básicos y ayudas salen de `antenas/guia.py` (`GRUPOS`, `TIPOS`, `BASICOS_AJUSTE`, `AYUDAS`, `AYUDAS_TIPO`; `guia.comprobar()` lo exige completo y lo pasa `comprobar_tipos.py`) y el estado (cinco: «Medida» = placa fabricada que cubre la banda, «Validada en simulación», «Banda incompleta», «Pendiente de validación», «No funciona») de `problemas.ESTADO`; **al añadir un tipo o un parámetro, completar los dos**. Miniaturas: `antenas/miniaturas/*.svg` (`herramientas/generar_miniaturas.py`; regenerarlas si cambia un generador). Plotly no se inicializa si su figura se pone con la pestaña oculta: se reenvía al entrar en Diseño. `antenas/biblioteca.py` guarda cada diseño en `Documentos\Chirptenna\disenos\<nombre>` (`diseno.json`, `simulacion/`, `fabricacion/`, `medidas/`); `CHIRPTENNA_DISENOS` cambia la ruta (úsala en pruebas para no ensuciar la del usuario) |
| `web/` | **Versión web lite** (GitHub Pages, https://sqtactical.github.io/chirptenna/): diseñar, ver y descargar para KiCad (`.kicad_pcb`, huella, DXF, `diseno.json`, LÉEME); sin simulación ni DRC de KiCad. Mismo flujo que el escritorio: galería (sale al instante con `catalogo.json` y `miniaturas/` precalculados por `construir_web.py`, mientras Pyodide carga), selector de tipo propio con descripción y estado, básicos + «Ajustes avanzados» y burbuja «?» por parámetro. `index.html` + `app.js` (interfaz, sin frameworks; SVG propio) + `motor.js` (Web Worker con **Pyodide 0.29.3**: numpy, shapely, ezdxf por micropip). Python corre en el navegador: `antenas/web_api.py` (JSON de entrada y salida: `catalogo`, `dimensionar`, `generar`, `exportar` → zip; `VERSION_API`). `herramientas/construir_web.py [salida]` copia `web/` y empaqueta el **núcleo** (`NUCLEO`: lo que importa `web_api`, sin openEMS/NanoVNA/NiceGUI/matplotlib/KiCad; falla si se cuela algo) en `py/antenas.zip`; en local, launch.json "web-lite" (puerto 8095, sirve `salidas/web`). Textos compartidos con el escritorio en `antenas/presentacion.py` (bandas, serigrafía, etiquetas de `info`, parámetros visibles). `herramientas/prueba_web.py`: Playwright + Chromium genera todos los tipos del catálogo en dos bandas dentro de Pyodide y pasa el DRC de KiCad (en la CI; `PRUEBA_WEB_CANAL=msedge` en local). `.github/workflows/web.yml` publica con cada release (o a mano) |
| *(fuera de este repo)* | **Chirptenna VNA** (asistente web del NanoVNA, Web Serial) vive en su propio repositorio, `Chirptenna-VNA` (local: `Documentos\Chirptenna-VNA`; GitHub público de `sqtactical`). Es independiente para servir con cualquier antena; reutiliza el protocolo de `vna/nanovna.py` y la calibración de `vna/calibracion.py` (sus pruebas comparan contra ellas). Lo que se aprenda allí va en su `CLAUDE.md` |
| `cupon/` | Cupones de εr en placas de 100 × 100 mm: `generar_cupon.py` → `cupon_A/` (anillos 868 MHz y 2,4 GHz) y `cupon_B/` (anillo 5,8 GHz n=3, líneas abiertas S80/S30, líneas en L L64/L17, CPWG de 50 Ω con valla de vías y microstrip de 100 Ω), cada una con placa, Gerber, zip para JLC, DRC, `diseno.json` y leyenda en la serigrafía inferior; radios de los anillos ×0,93 (`CORRECCION_ANILLO`). `vista_gerber.py <cupón>`, `simular_anillo.py <anillo>` (openEMS con puertos MSL; caché por radio). `_antiguo_185x100/`: el cupón anterior |
| `placa_sim/` | Importador Gerber → openEMS de una placa entera (`simular_placa.py`) y `comparar_sim.py` |
| `salidas/` | Exportaciones de la interfaz (`salidas/<nombre>/`); `_pruebas/` son pruebas internas |
| `referencias/` | Modelos de antenas reales para comparar simulación y medida: `yagi_comercial.py` (Yagi 2,4/5,8 del usuario: dipolo plegado apilado con balun de «U», `python -m referencias.yagi_comercial [dibujar\|simular]` → `salidas/_referencias/`) |
| `herramientas/` | `comprobar_tipos.py`: **antes de cada release o cambio en un tipo**, genera y exporta todos los tipos y sus `VARIANTES` a 868 y 2441,75 MHz (124 placas el 24-11; DRC + reglas, ~4 min, código 1 si algo falla; resumen en `salidas/_comprobar_tipos`; `--parte i/n` lo reparte entre procesos, cada uno con su carpeta de salida, y `--sustrato 'PTFE ZYF265D 1,52 mm'` lo repite en otro material: hacerlo también, porque el FR4 no enseña los fallos de la línea ancha). `cola.py`: **cola FIFO de simulaciones** en `%LOCALAPPDATA%\antenas\cola` (`pendientes/`, `en_curso/`, `hechos/`, `registros/`): `añadir <nombre> <comando…>`, `ver`, `trabajar [--hilos 6]` (dos trabajadores = dos simulaciones a la vez; cogen por orden de nombre, así que se reordena renombrando; acaban tras 10 min sin trabajo). Usarla en vez de encadenar scripts de espera. `comparar_medida.py <simulado> <medida.s1p> [--banda a b] [--ventana a b]`: compara S11 simulado y medido (centro de banda a −10 dB, ancho, mínimo; `.json` + `.png`; hoja de ruta F1.2). `mantener_despierto.ps1`: evita la suspensión mientras haya simulaciones (SetThreadExecutionState; la pantalla sí puede apagarse); se cierra solo tras 10 min sin ellas (las detecta por línea de comandos o por un python con > 30 s de CPU por minuto). Lanzarlo en segundo plano junto a lotes largos. **Barridos** (`barrido.py`, `campana.py`, `cola_extra.py`, `resumen_barridos.py`, `doble_banda.py`) y **bibanda experimental** (`jpole_dual.py`, `rama_dual.py`, `radiacion_bibanda.py`, `diagrama_bibanda.py`, `topologias.py`, `sensibilidad_er.py`; ver lecciones 56–57 y 64–69) |
| `placas/` | Gerber + taladros + `FlyingProbeTesting.json` (EasyEDA/JLC) de 6 placas: Scho_Ka_mesh_v1.0, Scout_2.4_V1.3, Stick_18650_2.4G_v1.0, Stick_21700_v1.1, Stick_Touch_raw_v1.0 y Tracker_21700_v1.0. **Son datos de entrada: no modificarlos** |

### `vna/`
- `nanovna.py`: driver por USB serie (VID:PID 0483:5740, 115200 baudios, prompt `ch> `).
  Funciones: `medir()` (con `scan … 7`, máximo 101 puntos por barrido), `barrido_actual`,
  `fijar_barrido`, `listar_sd` / `leer_sd` (solo lectura) y `guardar_s1p` (Touchstone RI,
  50 Ω). El timeout del puerto se fija una sola vez, porque reconfigurarlo en caliente
  falla en Windows (error 31).
- `calibracion.py`: calibración en el PC. Para S11 usa el modelo de 3 términos (Ed, Es, Er);
  para S21, respuesta + aislamiento. Mide en bruto (`cal off`) en tramos de 101 puntos y
  luego restaura el estado del equipo. Se guarda en `calibraciones/<nombre>.npz` + `.json`.
- `calibrar_pc.py`: calibración guiada, un paso por ejecución: `iniciar <nombre> <MHz_ini>
  <MHz_fin> <puntos> [--equipo]` → `open` / `short` / `load` / `isoln` / `thru` →
  `terminar`. `verificar [nombre]` comprueba una calibración ya guardada. Detecta
  estándares mal puestos comparándolos con el OPEN.
- `asistente_vna.py`: operaciones para la interfaz (info del equipo, `CalibracionGuiada` OSL, verificar con
  la carga, medir en una ventana de la rejilla de calibración); cerrojo para no hablar con el equipo dos veces
  a la vez. `calibracion.comprobar_estandar` detecta estándares mal puestos (lo usan esto y `calibrar_pc.py`).
- `calibrar.py`: calibración SOL antigua, solo en la RAM del equipo, con 101 puntos.
  Queda sustituida por `calibrar_pc.py`.
- `medir_antena.py <nombre> <MHz_ini> <MHz_fin> [centro ini fin]`: genera S11, ROE, Smith
  y `.s1p`. Usa la calibración que tenga el equipo, no la del PC.
- `medir_antena_pc.py <nombre> [calibración] [--zoom MHz_ini MHz_fin]`: S11 de una antena con la
  calibración del PC (por defecto `completa_50k_2700M`, todo su rango); `.s1p` + `.json` (bandas a
  −10 dB, aviso si |S11| > 0,5 dB) + `.png` (S11, zoom, R/X).
- `medir_latiguillo.py <nombre> [long_mm|0] [calibración]`: retardo, longitud eléctrica,
  factor de velocidad y pérdida, con el extremo al aire. Usa la calibración del PC.
- `comparar.py <salida.png> a.s1p b.s1p … [--banda ini fin]`: superpone varias medidas.

**La onda animada** (30-12, botón «Ver la onda»): `antenas/onda_cli.py` repite la simulación ya ajustada con
`simulacion.simular(..., onda_f=f)` (volcados de campo, caché `_onda` que se borra) y `antenas/onda.py` reconstruye fuera
del dominio por Huygens y escribe `onda.html`. **La superficie tiene que envolver toda la placa** (si la corta, 26 % de
error; bien puesta, 0,3 %) y se reconstruye desde la superficie interior para que no haya costura. No va en la web (h5py).
Chirptenna Wire la saca sola con NEC2 (`wire/onda.py`).

## Reglas con el NanoVNA (obligatorias)

- NanoVNA-H, firmware DiSlord 1.2.42.
- **Nunca enviar `save`**: no se pisan los slots C0–C4 del equipo. `recall` solo lee.
- Después de medir, restaurar siempre el barrido y el estado de calibración del equipo
  (`try/finally`).
- La SD solo se lee por USB. Las calibraciones del equipo las guarda el usuario desde el menú.
- Calibración de referencia: `vna/calibraciones/completa_50k_2700M` (50 kHz–2,7 GHz,
  1010 puntos, OSL + THRU, sin aislamiento porque solo hay una carga). En la SD del equipo
  hay una copia de 101 puntos (`CAL-PCB.CAL`). Antes de medir, comprobarla con
  `calibrar_pc.py verificar`.
- Los scripts que tocan el equipo se ejecutan con el usuario delante: entre pasos hay que
  cambiar estándares o conexiones a mano. Pedirle que conecte lo necesario y esperar a
  que confirme.

## Convenciones de código

- Todo en español: nombres, comentarios, docstrings, mensajes y claves de JSON.
- **Idiomas de la interfaz (i18n, rama `i18n`)**: el castellano es el texto fuente y sirve de clave (estilo gettext).
  `antenas/i18n.py`: `tr('texto {0}', x)` traduce y formatea (si falta la traducción sale el castellano, nunca
  falla); `N_()` solo marca. Un idioma es `antenas/idiomas/<código>.json` (`_nombre` + `textos`): **para añadir uno,
  `python herramientas/i18n.py nuevo it Italiano`, traducir los valores y listo** (sale solo en el selector de la
  cabecera). Hoy: `es` (fuente), `en`, `fr` y `de` (traducidas por Claude, a revisar por hablantes nativos) y el
  easter egg **`lora`**: pseudoidioma calculado (`i18n.chirp`, sin fichero) que cambia cada letra por `/`, `\` o `_`
  y respeta números, unidades y marcas `{0}`; no sale en el selector (se activa con `?idioma=lora` o pinchando 5
  veces el grillo de la cabecera, y otros 5 lo quitan). Reglas: todo texto nuevo de la interfaz o de un mensaje al usuario va con `tr(...)`; en f-strings,
  `tr('plantilla {0:.1f}', valor)` (nunca f-string dentro de `tr`); **nada de `tr` a nivel de módulo ni en
  valores por defecto** (se evalúa al importar, con el idioma equivocado): los textos de datos estáticos
  (`guia`, `tipos`, `problemas.FIJOS`…) se dejan en castellano y la interfaz los traduce al mostrarlos
  (`tr(p.etiqueta)`). Las claves internas (nombres de tipo/parámetro de `diseno.json`, `BANDAS`, categorías de
  consejos) no se traducen. `herramientas/i18n.py faltan [código]` lista lo que falta (código 1; lo pasa la CI),
  `actualizar` añade claves nuevas, `limpiar` quita las que sobran. El idioma es global del proceso (interfaz de un
  solo usuario): `app.storage.general['idioma']`, `?idioma=en` en la URL o `CHIRPTENNA_IDIOMA`; el subproceso de
  simulación lo hereda. **Web lite**: `web/app.js` usa `T('texto {0}', x)` y los elementos con `data-t` de
  `index.html` (vacío = su texto; `data-t='…'` = la clave, con marcas HTML), carga `idiomas/<código>.json` (los mismos
  catálogos, copiados por `construir_web.py`) y manda `idioma` a Python, que traduce consejos, avisos, comprobaciones y
  el LÉEME del zip; `herramientas/i18n.py` extrae también esos textos. La serigrafía de la placa usa el idioma
  elegido (`vivo`/`malla`, texto del reflector).
- Unidades: la geometría de openEMS en mm (`SetDeltaUnit(1e-3)`) y las frecuencias
  internas en Hz. En la línea de comandos se pasan MHz y en los resúmenes se escriben GHz
  o MHz, con la unidad en el nombre de la clave (`f_centro_banda_GHz`, `longitud_mm`).
- Cada script de prueba o medida genera un `.json` resumen y un `.png` con matplotlib
  (backend `Agg`). Las claves que empiezan por `_` son datos internos y no se guardan.
- Las simulaciones van a `%TEMP%\fase0_*`, con caché por geometría: si ya existen
  `port_ut_1` / `port_it_1` (y `nf2ff_E_0.h5`), no se vuelve a simular.
- Hay que importar `comun` **antes** que `CSXCAD` / `openEMS`, porque fija `CSXCAD_INSTALL_PATH`.
- El material por defecto es el FR4 de JLC: εr 4,5 (valor de su calculadora de impedancias
  para 2 capas; los scripts de `fase0` aún usan 4,4), tanδ 0,02 y 1,6 mm. En openEMS las
  pérdidas se modelan con `kappa = 2π f0 ε0 εr tanδ`.

## Lecciones aprendidas (no repetir errores)

1. La fórmula analítica del monopolo falla un 27 %. Hay que meter la simulación en el
   bucle de ajuste (secante, 1–3 iteraciones).
2. El criterio de ajuste es el **centro geométrico de la banda a −10 dB**, no el mínimo de
   S11 ni Im{Zin}=0. Con planos de masa pequeños hay varios mínimos y van saltando de uno a otro.
3. El centro de NF2FF (`CalcNF2FF(center=…)`) se pasa en **metros**, no en unidades de malla.
4. Precisión de malla: ×1 es rápida para iterar (la frecuencia sale un ~2 % baja en el
   dipolo) y ×2 sirve para el diseño final. ×4 tarda unos 35 min.
5. Dipolo validado: L/λ = 0,456 / 0,461 / 0,465 (×1/×2/×4) y R ≈ 72 Ω, frente a la teoría
   (≈0,47 y 70–73 Ω). Monopolo de 2,45 GHz ajustado: tira de 23,63 mm, ganancia 3,1 dBi
   y eficiencia de radiación del 90 %.
6. Medir εr con pistas de placas reales: la masa incompleta debajo no descarta una pista,
   porque la geometría real se simula y se ajusta εr. Lo que sí la descarta son ramas,
   vías, varios anchos, longitud < 30 mm o no tener masa a menos de 3 mm de un extremo.
7. Al guiar al usuario para soldar en la cara inferior, la imagen va **espejada** (como se
   ve al darle la vuelta a la placa) y se puede girar 180° con `--giro180` para que
   coincida con su foto.
8. Las coordenadas de `FlyingProbeTesting.json` están en mil (×0,0254 → mm).
9. Medir εr con una placa real sin montar (Scout) no funciona: la placa entera radia y
   resuena con el cobre suelto, y simularla exige resolver huecos de ~0,2 mm (si no, el
   modelo queda en cortocircuito). Para εr hace falta un cupón dedicado.
10. En openEMS, un hueco más fino que la malla cortocircuita el cobre a ambos lados.
    Comprobar siempre Z a baja frecuencia (abierto ≈ capacitivo, no ≈ 0 Ω) antes de ajustar.
11. Ficheros `.kicad_pcb` escritos a mano (formato v8, `version 20240108`; KiCad 10 los lee):
    dentro de una huella, la posición de los pads y propiedades es **relativa a la huella** y el
    ángulo del pad es absoluto. El cobre con forma libre va como **pad custom** (con net) o como
    **zona rellena** con `filled_polygon`; los `gr_poly` en cobre no tienen net y el DRC los ve
    como cortocircuitos. Zonas de la misma net que se solapan con la misma prioridad dan error:
    fundirlas antes. Cobre a ≥ 0,5 mm del borde (mínimo por defecto de KiCad).
12. `AddMSLPort` de openEMS necesita la malla ya definida (≥ 5 líneas en la dirección de propagación).
13. Al reescribir ficheros desde PowerShell 5.1, `Get-Content`/`Set-Content` sin `-Encoding utf8`
    rompen las tildes: usar las herramientas de edición o `[IO.File]` con UTF-8.
15. Plano de masa de los monopolos (`tipos.largo_masa_monopolo`, `_f_monopolo`): modelo de dipolo
    asimétrico. Si la masa es ≥ λ/4 efectivo no influye; si es más corta, radiador + masa ≈ λ/2
    efectivo y hay que alargar el radiador. Encoger la masa no reduce el largo total: lo que
    compacta es el ancho automático y el radiador fractal. Modos: manual, λ/4, λ/8 y mínimo (12 mm,
    para el SMA). Sin validar con simulación (Fase 2).
16. Con contorno no rectangular (`geometria.contorno_placa`), recortar también la masa con
    `contorno.buffer(-BORDE_COBRE)`: si no, las esquinas redondeadas dejan cobre fuera del margen
    y el DRC de KiCad da `copper_edge_clearance`.
17. `FDTD.Run` de openEMS **cambia el directorio de trabajo** al de la simulación: todas las rutas
    de salida tienen que ser absolutas.
18. Los JSON escritos con `Set-Content -Encoding utf8` (PowerShell 5.1) llevan BOM: leer con
    `encoding='utf-8-sig'`.
19. En la interfaz, la simulación va en un subproceso (`subprocess.Popen` + hilo lector +
    `ui.timer`), con `PYTHONIOENCODING=utf-8`; así la página no se bloquea durante minutos.
20. Malla de `simulacion.simular`: paso en la placa = mín(λ_sustrato/N, pista mín./2, hueco mín./2).
    `hueco_minimo` usa un umbral relativo a s × perímetro para no confundir las muescas en V de
    Koch con huecos; los huecos conocidos (paso del Hilbert/meandro, CPS de la Yagi, muesca de
    inserción del array) se pasan en `info['hueco_minimo_mm']`.
21. Ajuste por simulación: mantener la **malla fija** entre iteraciones (si cambia, la frecuencia salta
    varios % y la secante oscila); pasos acotados a ±30 %; si no hay banda a −10 dB usar el cruce
    por cero de la reactancia en los terminales (quitando la línea de 50 Ω) y no fiarse de un
    mínimo de S11 en el borde del rango.
22. Ajustabilidad física: a 2,4 GHz un 1 % de frecuencia son ~0,25 mm de pista; los tramos con
    puente necesitan ≥ 1,5 mm (estaño) o 2,2 mm (0 Ω 0603) y las marcas ≥ 1,2 mm de separación, así
    que los pasos reales son más gruesos que los pedidos (el programa los recalcula y los indica).
23. Exportación con ajuste: cada pieza de cobre de la cara superior es un pad custom con su net
    (ANT en el conector, GND en las islas de la red en π, ANT_n el resto) para que el DRC no vea
    cortocircuitos entre tramos, componentes y radiador.
24. Lo que toca el NanoVNA (incluido el botón «Medir» de la interfaz) solo con el usuario delante.
25. `ancho_minimo` no ve una pista estrecha si es corta respecto al perímetro total (el transformador
    de 0,7 mm del parche): la malla quedó en 1,2 mm, el parche salió desconectado y el ajuste persiguió
    una resonancia falsa (η 2 %). Cada generador debe declarar `info['pista_minima_mm']` y
    `info['hueco_minimo_mm']`; `simular` avisa si η < 10 %.
26. El Sierpinski se toca en vértices (ancho cero) y su vértice inferior es un punto: conexión
    dependiente de la malla y resonancias que saltan. Ahora lleva `cuello` (uniones de ~1 mm) y la
    línea entra en el triángulo hasta su ancho.
27. La quasi-Yagi resuena donde toca pero da ~15 Ω en el objetivo: tras ajustar la frecuencia,
    `simulacion._ajustar_adaptacion` varía `alto_cps` (`PARAM_ADAPTACION`) buscando el mínimo de S11.
28. Coste del FDTD: el paso de tiempo lo fija la celda más pequeña, así que una pista fina a baja
    frecuencia es carísima (Hilbert de 868 MHz con celdas de 0,22 mm: >3 h por iteración). La malla
    adaptada (`malla='adaptada'`, `lineas_adaptadas`) reduce celdas pero no los pasos. Sus líneas
    finas deben caer en la rejilla de la uniforme: con rejillas sueltas por zona salían celdas
    diminutas (más lenta) y el meandro se rompió (−8,7 %, η 0,8 %). Alineada, validada con
    `comparar_mallas` (meandro, Koch, Yagi, J-pole de Koch): |Δf| ≤ 0,1 %, misma ganancia y η
    (±0,2 dB / ±5 %); hasta ~30 % más rápida en placas alargadas, igual en las compactas.
29. Exportación: una pieza de B.Cu con huecos se parte (`sin_agujeros`) en trozos que se solapan;
    cada trozo lleva una prioridad de zona distinta para que el DRC no dé `zones_intersect`.
30. Vías en la simulación: `Antena.vias` [(x, y)] → hilo PEC vertical (`AddBox` degenerado) de cara a
    cara; una caja del diámetro real, más fina que la celda, puede desaparecer de la malla. **El hilo solo
    existe si cae exactamente en una línea de malla** (openEMS lo descarta sin avisar): `simular` lo lleva
    a la línea más cercana una vez hecha la malla. Hasta el 01-11 no se hacía: las vías de la Yagi
    comercial y el hilo del coaxial del panel no estaban en el modelo (la caché lleva 'en_malla' en la clave).
31. Yagi: con parásitos cerca, el dipolo excitado baja a ~10–15 Ω (física de toda Yagi, no del tipo
    de dipolo). Con alimentación directa solo adapta alejando el reflector (~0,35 λ); para una placa
    compacta hace falta transformar (λ/4 en el boom) o un dipolo plegado. Las separaciones de una
    Yagi van en λ0, no proporcionales al largo de los elementos (con Koch encogerían).
32. Los valores por defecto de los parámetros están pensados para 2,4 GHz (salvo el Hilbert, de
    868 MHz). Al cambiar de banda, `dimensionar` escala con λ las medidas de `tipos.ESCALABLES`
    (modo `escalado` = 1); sin ello, a 868/433 MHz las pistas de 1 mm quedan finas (malla fina y paso
    de tiempo pequeño → simulación muy lenta) y a 5,8 GHz los huecos quedan grandes. `ajustar` llama a
    `dimensionar(..., fijos=parámetros recibidos)` para no deshacer una medida fijada a mano. No escalar lo
    fijado por la impedancia con el grosor del FR4 ni lo de fabricación/conector; en los fractales
    densos la pista va con el paso de la curva, no con λ.
33. `antena.info` solo con tipos de Python (float, no `np.float64`): la interfaz hacía
    `v in (None, [], {})` y con numpy revienta (error 500 al elegir el array). Tras cambiar `gui/app.py`
    hay que reiniciar el servidor de la interfaz (no recarga solo).
14. Las curvas densas (Hilbert de orden alto) pueden pisarse y fundirse en un bloque macizo sin
    que se note en los huecos: `fabricacion.comprobar` compara el área con largo × ancho.34. Panel de dipolos (`panel_dipolos`): reflector = `Antena.reflector` (lámina PEC en z = −separación + hilo
    vertical de la malla del coaxial); puerto `tipo='pasante'` (vertical en el centro). Al exportar, el
    taladro del coaxial es un NPTH con el cobre retirado alrededor (`HOLGURA_TALADRO`); las aperturas de
    máscara van como `fp_poly` dentro de la huella con `allow_soldermask_bridges` (como `gr_poly` sueltos
    el DRC da `solder_mask_bridge`) y una zona sin ningún pad de su net da `isolated_copper` (se añade un pad GND).
35. Arrays con red corporativa (panel 2×2): S11 ondulado de −10…−15 dB en ~1,9–3 GHz, así que el centro de
    la banda a −10 dB salta ±20 % con cambios de 0,5 mm y la secante oscila. `ajustar` no itera la frecuencia
    en la familia `panel` (una simulación, luego adaptación si S11 > −10 dB) y calcula el diagrama en f_obj
    (`simular(..., f_radiacion=)`); lo que fija la frecuencia útil es la ganancia frente a f, no S11. Igual en la
    familia `array` (el 2×2 de parches: 28,6 mm → 2382 MHz y 27,9 mm → 2105 MHz; 5 h por iteración).
36. Panel con todos los dipolos antipodales iguales: el haz del 2×2 sale 9° inclinado en el plano E (−1,1 dB
    de frente; 3° en el 4×4). No es el coaxial (sin su hilo sale idéntico: el hilo de λ/4 al reflector hace de
    choque) ni el dipolo (solo, es simétrico): las columnas se desfasan ~45° por el acoplo distinto. Por
    defecto (`simetrico` = 1) cada bloque 2×2 lleva la columna izquierda espejada y un cruce de tiras con dos
    vías en su rama (`directivas.HUECO_CRUCE`). `exportar.placa_kicad` saca `Antena.vias` y reparte nets por
    grupos conectados a través de ellas (ANT el del conector, GND el del cobre inferior): con el cruce hay
    cobre inferior ANT y superior GND. **La inclinación resultó ser un artefacto de la simulación**: el panel
    entero reflejado en x (variante `espejo`) también sale hacia φ 180°, y el simétrico con las vías ya
    conectadas igual (9°). La causa sigue sin aparecer.
37. Mirar siempre `FDTD timestep is` en el log: las líneas del puerto y de los bordes no caen en la rejilla y,
    si quedan a micras de otra, la celda diminuta hunde el paso (6e-19 s en la quasi-Yagi y el array de
    parches, 27× menor en el Hilbert): 400 000 pasos sin converger y resultado basura. `simular` funde las
    líneas a menos de `FUSION_LINEAS` × paso (prioridad: puerto > rejilla y caras > resto; la primera
    versión quitaba a veces la línea del puerto y el Hilbert corrió 40 min con energía 0: ahora `simular`
    se para si alguna coordenada del puerto no está en la malla); esas
    mallas guardan la caché en `<clave>_f`. La caché solo cuenta si la tensión del puerto se apagó
    (`_terminada`): antes bastaba con que existiera `port_ut_1`, y una simulación parada a mano dejaba
    una caché «hecha» de una muestra (error `index 1 is out of bounds` en `CalcPort`).
41. **Calibración de las estimaciones** (`herramientas/calibrar_estimaciones.py` → `antenas/calibracion_estimaciones.json`):
    factor f_simulada/f_fórmula por tipo (y por iteración en los fractales: `tipos.clave_calibracion`), por
    banda e interpolado en log f; `estimar_f` (y con ello `dimensionar` e `info['f_estimada_MHz']`) lo aplica;
    `estimar_f(..., calibrada=False)` da la fórmula sola. Los rótulos de las marcas NO lo usan (van con
    `k_sim`). Solo usa `_validacion2..4` (lo anterior es de otros generadores). Con ella el tamaño inicial
    queda a 0–3 % del ajustado (antes hasta 20 %). Regenerarla tras nuevas simulaciones y reiniciar la interfaz.
42. Mirar SIEMPRE la dirección del haz en las directivas (`direccion_max`; φ 90° = +y, hacia los directores):
    la Yagi con boom de Koch (3 directores) y la quasi-Yagi de Koch salen hacia −y (hacia el reflector),
    y las rectas hacia +y. Causa (`herramientas/diag_yagi_boom.py`: recto bien con reflector 1,05; Koch al
    revés con 1,05): el excitado son dos brazos de Koch de L/2 y los parásitos eran una sola curva de Koch
    de L, con muescas el doble de grandes y eléctricamente más corta: el reflector hacía de director.
    Corregido en `directivas._elemento` (parásitos con la forma del excitado; rectos sin cambios).
43. Ranura del parche: su profundidad se mide desde el borde radiante (el más bajo del parche), no desde la
    entrada; en el Minkowski de iteración 3 la entrante central ya mete la entrada ~L/6 y la línea llegaba al
    centro (1,7 Ω, −15 dBi).
44. COCO impresa: cada tramo debe ser una microstrip (tira estrecha = vivo arriba, ancha = malla abajo). Con
    las dos tiras iguales la línea queda equilibrada, las corrientes se cancelan y no radia (η 8 %, −6 dBi).
    Lo que radia es la corriente por la cara exterior de las mallas, que el cruce de vías pone en fase.
45. Yagi con boom, `alimentacion` = 2: dipolo plegado (brazo partido como el normal + conductor superior entero
    en F.Cu, unido al brazo inferior por una vía en el extremo izquierdo): ×4 la impedancia, para adaptar con
    el reflector cerca sin transformador. La antena queda en cortocircuito en continua (vivo–masa por la
    vía): `exportar.placa_kicad` lo detecta (grupo del conector con cobre inferior) y lo pone todo en GND,
    pad central del SMA incluido; si no, el DRC da `shorting_items`.
40. Serigrafía de las placas exportadas: `exportar_todo(..., etiqueta=[líneas])` rotula la cara inferior sobre
    la masa (o, sin masa, lejos del cobre superior) y a > 7,5 mm del SMA (sus vías), buscando en rejilla
    dónde cabe (`_hueco_texto`, letra 1,2 → 0,8 mm, trazo ≥ 0,15 mm, girada si hace falta; quita líneas por
    el final si no cabe). «vivo»/«malla» y las referencias de los puentes buscan sitio dentro de la placa
    (en puntas estrechas, solo el número del puente). Comprobar con `kicad-cli pcb render`.
    **Logo** (`exportar_todo(..., logo=True)`, `antenas/logo.py`): el grillo y «Chirptenna» como polígonos de
    shapely (texto con `TextPath` de DejaVu Sans Bold, par-impar para los huecos de las letras), trazos ≥ 0,16 mm,
    `gr_poly` rellenos en B.SilkS espejados en x; girado −90° para leerse como el texto girado de KiCad. Hay que
    pasar la geometría por `_valida` (make_valid + `set_precision` 1 µm): las Koch engordadas dan
    «non-noded intersection» en GEOS. `_serigrafia` prueba logo→texto y texto→logo y prioriza: logo (si se pidió),
    1.ª línea, resto de líneas, tamaño. `logo`: 'grande' (14 → 7 mm, luego el pequeño), 'pequeno' (6 → 4 mm,
    solo el grillo en placas estrechas) o None; con logo, si no cabe ni el grillo, la palabra «Chirptenna».
    **Decisión del usuario (04-11): logo grande por defecto, pero se puede quitar**, con un aviso amable que pide
    mencionar el proyecto (`AVISO_SIN_LOGO`). No forzarlo: es software libre (AGPL; se quita igual) y la placa es del usuario.
    La selección (`serigrafia` en `diseno.json`; `logo` antes era bool) se recupera al abrir. La huella
    `.kicad_mod` no lleva logo.
38. Las marcas de corte y `f_sin_cortar_MHz` se rotulan con la estimación analítica, que falla un ~5 %. Al
    acabar, `ajustar` guarda en los parámetros `k_sim` = f simulada sin cortar / estimada (`tipos.k_sim`), y
    los generadores con marcas (monopolos, parche, J-pole, quasi-Yagi) lo aplican solo a los rótulos; la
    geometría de las marcas es relativa y no cambia.
46. Aligerado (`tipos._aligerar`, `geometria.ventanas_aligerado`): las ventanas son **huecos del contorno**
    (`contorno.interiors`). Todo lo que use el contorno debe mirar también los interiores: simulación (aire con
    prioridad 1 sobre el FR4), Edge.Cuts, vista y distancia del cobre al borde (`contorno.boundary`). Evitan
    taladros, el SMA y el coaxial pasante, y dejan una espina central y nervios cada `paso`.
47. Interfaz: el fondo de la página se fija en CSS (`body.body--light` / `body.body--dark`): transparente se
    veía negro con el navegador en tema oscuro. Tema automático/claro/oscuro con el botón de la cabecera
    (`ui.dark_mode`; preferencia en `app.storage.general`, carpeta `.nicegui/` ignorada por git). Toda figura
    de Plotly pasa por `T(fig)` para adaptarse al tema; una gráfica nueva sin `T()` sale blanca en oscuro.
    **No usar las clases de color de Quasar para texto** (`text-grey-8`, `text-blue-grey-9`, `color=` de
    `ui.icon`…): en NiceGUI 3 van en un `@layer` con `!important` y ninguna regla propia las puede cambiar en
    oscuro. Usar las propias de `gui/app.py`: `texto-sec`, `texto-aviso`, `texto-violeta`, `icono-titulo`,
    `pestanas` (cada una con su variante `.body--dark`). **Diseño visual (13-11, inspirado en compilador.albacetemesh.es)**: fondo índigo profundo con acentos dorados tipo ENIG (como un PCB; se evitó el verde para no parecerse a Meshtastic), tarjetas de 17 px con borde, cabecera
    con degradado, pestañas en píldora, portada con «eyebrow» en la galería. Todo con variables CSS de `body.body--light`/`body.body--dark` (`--fondo`, `--tarjeta`, `--texto`,
    `--muted`, `--linea`, `--acento`, `--suave`…) en el `ui.add_css` de `gui/app.py`: usar esas variables en lugar de colores sueltos; los campos son `outlined dense` por
    `default_props`. Tras tocar el CSS hay que **reiniciar el servidor** (no recarga). Las capturas de `docs/capturas/` (README y manuales) se regeneran con `herramientas/capturas_readme.py` (Edge sin ventana por CDP con espera real: `--screenshot` con tiempo virtual o `--timeout` sale a medio pintar y sin Plotly); rehechas el 22-12 (con `--lanzador herramientas/lanzar_app_claude.py`).
49. **Entorno de la sesión de Claude** (no del usuario): el venv `%LOCALAPPDATA%\antenas` lo creó un proceso de la app de
    Claude y vive virtualizado en `AppData\Local\Packages\Claude_…\LocalCache`; `Path.resolve()` de un archivo da esa ruta
    y la de su carpeta no. Consecuencias: NiceGUI responde **403** a sus módulos ESM (Plotly sale en blanco) y pip falla
    («Resource name escapes package»). Para verificar la interfaz aquí, lanzarla con **`herramientas/lanzar_app_claude.py`**
    (24-11: cambia `Path.resolve` para devolver la ruta sin virtualizar; con él Plotly sale y `capturas_readme.py --lanzador`
    funciona); los menús de Quasar no se abren
    con el panel del navegador oculto: usar Edge sin ventana por CDP. En el ordenador del usuario no pasa nada de esto.
48. **Versión web (Pyodide)**: todas las versiones de Pyodide (0.27–0.29) traen shapely 2.0.7 con **GEOS 3.12**, más
    antiguo que el de escritorio, y uniones o diferencias delicadas (Sierpinski, aperturas de `fabricacion.comprobar`)
    lanzan `TopologyException`/«non-noded intersection». En Pyodide esa excepción de C++ **tumba el intérprete**
    («Pyodide has suffered a fatal error»), no se puede capturar. `antenas/robusto.activar()` (solo en el navegador,
    desde `web_api`) hace que union/difference/intersection/symmetric_difference/union_all usen `grid_size` = 0,1 µm:
    GEOS pasa al redondeo robusto, que no falla. Validado (09-11, 16 tipos): DRC de KiCad 32/32 con el modo robusto, cobre ±0,19 mm².
    `fabricacion.comprobar` ya usa `grid_size` siempre. Al añadir código de geometría, probarlo también en la web
    (`prueba_web.py`). El texto del logo («Chirptenna») va precalculado en `antenas/logo_texto.json`
    (`herramientas/generar_logo_texto.py`) para no necesitar matplotlib.
39. Parches (`parche_rectangular`, `parche_minkowski`): `alimentacion` 0 = por el borde con transformador
    λ/4; 1 = por ranura (inset) hasta R = R_borde·cos²(π·d/L) = 50 Ω (`muesca` en mm, 0 = estimada;
    `hueco_muesca`). Con ranura la línea solo cruza el margen de masa (se ignora `largo_alimentacion`) y
    `ajustar` afina la profundidad de la ranura como parámetro de adaptación. En la interfaz se llama
    «ranura» para no confundirla con la «muesca» del fractal de Minkowski. Minkowski de 868 MHz:
    93 × 148 mm con transformador, 93 × 93 mm con ranura.
50. **Unidades de `tipos.dimensionar` y `simulacion.simular`: Hz** (la CLI y la interfaz trabajan en MHz y
    multiplican). Pasar MHz da antenas de kilómetros (el parche) o topadas contra el límite del parámetro (los
    monopolos) y la malla revienta sin avisar.
51. **GPU (rama `gpu-pruebas`, publicada el 06-11; en la v0.2.0 va en `main` como opción)**: `antenas/gpu.py` lanza el `openEMS.exe` de `master` con `--engine=gpu`
    (escribe el XML con `FDTD.Write2XML`; el wheel 0.37 no elige motor). Por defecto se usa si está disponible;
    `ANTENAS_GPU=0` fuerza la CPU (ajustes finales). Se compiló en `%LOCALAPPDATA%\Programs\gpu-build` (CMake, Ninja,
    CUDA 12.9 redistribuible, cabeceras HIP, vcpkg, MSVC 14.44 portable: nvcc 12.9 no soporta el 14.51 de VS 18).
    `herramientas/comparar_gpu.py <tipo…> [--radiacion]` compara CPU y GPU (~10–13× más rápida en una RTX 3050
    Laptop; f ≤ 0,06 %, S11 ≤ 0,6 dB, Z ≤ 3 Ω). Con una sola GPU, una simulación a la vez. **Medido el 05-12 (RTX 3050 Laptop, bigote de 2,5 M de celdas)**: una sola ~112 s; dos a la vez 276 s (más lento que las dos seguidas, 224 s) y una de ellas se quedó colgada; `ANTENAS_GPU_PARALELO=1` en `barrido.py` quita el bloqueo, pero no compensa. Para dejar el equipo despierto con simulaciones en GPU, `herramientas/mantener_despierto.ps1` no sirve (las detecta por CPU y se cierra a los 10 min): usar un bucle con `SetThreadExecutionState(0x80000001)` mientras viva la cadena. **Ruido de la GPU (05-12)**: parar y reanudar openEMS (ciclo de trabajo) no baja el consumo (la cola de kernels sigue). Lo que sí: fijar el reloj con `nvidia-smi -lgc 900,900` en una consola de administrador (la RTX 3050 Laptop no deja cambiar el límite de potencia: `-pl` «not supported»): de 1820 MHz y 70 W a 900 MHz y 30 W, 51–59 °C en vez de 65. Se quita con `nvidia-smi -rgc` (también se pierde al reiniciar).
52. **Panel y malla (06-11)**: en el panel la frecuencia sale hasta ~10 % distinta según la malla (la primera iteración de
    `ajustar`, con malla automática, da 2525 MHz y las siguientes, con el paso fijado al 90 %, 2284 MHz con el mismo
    largo). Para afinarlo, fijar el paso con una simulación de calibración y elegir por **S11 en toda la banda**, no por
    el «centro de banda» (salta con el S11 ondulado): `herramientas/barrido_panel.py <tamano> <elemento> <largos,…> [etiqueta] [param=valor,…]` (GPU). Resultados 2,4 GHz: Sierpinski it. 2 a 18,2 mm (−23,6 dB, 12,6 dBi), recto a
    19,14 mm (−16,3 dB, 12,1 dBi), bowtie liso a 18,4 mm (irregular); las iteraciones 1, 2 y 3 de Sierpinski dan lo mismo
    (18,2 mm, −20,9/−23,6/−24,8 dB, 12,6 dBi, η 78 %): el largo no depende de la iteración. COCO a 868 MHz: η 26 %, −2 dBi. Con malla fina el haz del 2×2 sale de frente
    (0–3°): la inclinación de 9° de la lección 36 era un artefacto de la malla. `directivas.K_BOWTIE_PANEL` y
    `K_MALLA_FINA_PANEL` y `dipolos.K_BOWTIE`/`K_SIERPINSKI` salen de ahí.
53. **Bowtie = tipo propio** (dipolo_bowtie, 06-11): mismo generador que el dipolo (dipolos.generar_dipolo; con orma > 0 el Antena.tipo sale dipolo_bowtie) pero entrada propia en la galería y en el catálogo. El dipolo ya no tiene orma/pertura/iteracion_s. Un diseno.json viejo con clave dipolo y orma > 0 sigue generando (los parámetros extra se aplican igual).
54. **Parche circular (parche_circular, 06-11): sin testear ni validar.** Parche casi cuadrado con dos esquinas opuestas cortadas (corte = fracción del lado, diagonal elige cuáles) y alimentación por el borde; reutiliza _generar_parche (poligono_parche aplica el corte). Falta: simular la razón axial (el NF2FF solo guarda ganancia), el sentido de giro (GPS e Iridium son RHCP) y calibrar tamaño y corte. Bandas nuevas (915 ISM, 1,2 GHz, GPS L1, Iridium, 5,8 GHz) en presentacion.BANDAS: solo 868 MHz y 2,4 GHz están simuladas.
55. **Siete tipos nuevos sin validar (06-11)**: ifa y pifa (F invertida; familia monopolo, vía de cortocircuito a masa en Antena.vias, el exportador la trata como un cortocircuito en continua), dipolo_sleeve (monopolo con masa manual en forma de manga), ivaldi (antipodal, dipolos.generar_vivaldi), colineal_dipolos (dipolos en fila: brazo inferior bajo la línea y superior a continuación, unidos por microstrip de λg; dipolos.generar_colineal_dipolos), parche_ranura (ranura en U en poligono_parche) y parche_apilado (en realidad un parásito acoplado en la misma cara: un apilado de verdad necesita segunda placa y no está modelado). Todos con estado «pendiente» y aviso de sin testear en problemas.py; faltan simulación, calibración y revisión. La colineal con coaxial real a lo largo de la placa no se hizo: openEMS solo modela el coaxial como puerto.
56. **Barrido genérico de parámetros** (`herramientas/barrido.py <tipo> <f_MHz|banda> param=v1,v2… [--modo grid|uno] [--top N]`): simula en GPU todas las combinaciones (o cada parámetro por separado) con la malla fija del paso más fino, y da el peor S11 en la banda, la banda a −10 dB, Z en el objetivo y, de las mejores, ganancia, eficiencia, dirección y polarización (`simulacion.simular` guarda `ar_dB_max`, `ar_dB_theta0`, `pol_max`, `pol_theta0`; RHCP = Eθ + jEφ dominante con e^{jωt}: comprobar el sentido con un parche circular conocido). Resultados en `salidas/_barridos/<etiqueta>/`; se retoma si se corta; un bloqueo (`%LOCALAPPDATA%\antenas\gpu.lock`) evita dos barridos a la vez en la GPU. `herramientas/campana_nuevos.ps1` lanza los de los 8 tipos nuevos.
57. **Campaña de barridos en GPU (`herramientas/campana.py`)**: etapa A = una simulación por tipo y banda (868, 915 ISM, 1,2 GHz, GPS L1, Iridium, 2,4 y 5,8 GHz) con el tamaño de `dimensionar`; etapa B = barrido de varios parámetros (`TABLA_B`, factores `xF` sobre el tamaño ajustado: valen en cualquier banda) donde A sale mal (peor S11 en la banda > −10 dB o resonancia a más del 3 %). Todo con `--radiacion` (ganancia, eficiencia y polarización en cada configuración). Resultados en `salidas/_barridos/<A|B>_<tipo>_<banda>` y `salidas/_campana/resumen.csv`; reanudable. En `barrido.py`, los parámetros discretos (iteración, orden…) recalculan el tamaño base de cada combinación.
58. **Monopolo de punta de flecha de Sierpinski (`monopolo_flecha`, 06-11): curiosidad, sin validar.** Una sola pista (sistema L de 60°, `geometria.flecha_sierpinski`) que rellena un triángulo con la base sobre el eje de alimentación; longitud total = base·(3/2)^iteración; la pista va con la base (`escala_conjunta`) para que las vueltas no se pisen. No hay una antena publicada conocida con esta curva (la búsqueda solo dio el gasket de Sierpinski). Longitud equivalente = base·(1 + 0,35·(1,5^it − 1)) sin calibrar. Entra en `herramientas/campana.py`.
59. **Sierpinski de dos bandas (`multibanda` = 1, 06-11)**: el monopolo de Sierpinski resuena en un armónico a ~3× la fundamental (no ×2: con apertura 60° la razón es 3,3 y baja con la apertura hasta ~3,1 a 90°; más allá aparecen modos nuevos y empeora). Con apertura 85°, iteración 2 y altura = 0,98 × el tamaño de una banda se cubren 868–870 MHz y 2400–2483,5 MHz con una sola alimentación (S11 −13 y −11,6 dB con malla de 0,7 mm; G 2,2 y 4,5 dBi, η 92 y 88 %; placa ~96 × 115 mm). `tipos.dimensionar` lo aplica (`MULTIBANDA_SIERPINSKI`) y `simulacion.ajustar` hace una sola simulación de banda ancha (0,45–3,8 ×) con el diagrama en f_obj. Solo simulado con esa pareja de bandas; probado con el monopolo, no con el bowtie de Sierpinski.
60. **Sierpinski de dos bandas para LoRa (06-11)**: con apertura 85°, iteración 2 y altura 50,17 mm se cubren 868–870 y 2400–2483,5 MHz (−13,0 y −11,6 dB); con 49,7 mm, 902–928 (915) o 863–928 MHz (antena «universal») y 2,4 GHz a −10,0 y −9,7 dB (justo, sin centrar, una simulación por configuración). `tipos.MULTIBANDA_ALTURAS` guarda esos puntos simulados y la banda predefinida «LoRa 863–928 MHz» (`presentacion.BANDAS`) elige el universal. A 915 MHz la banda alta (razón 2,67) es la que se queda corta; subir la altura mejora 2,4 GHz y empeora la banda baja.
61. **Campaña de GPU del 06–07-11 (resultados en `docs/desarrollo/barridos_gpu.md`)**: de 868 MHz a 5,8 GHz van (S11 ≤ −10 dB en
    simulación, centrados) los monopolos recto/Koch/meandro/Sierpinski, dipolo, bowtie y sleeve; IFA y PIFA a 868 MHz, 2,4 y
    5,8 GHz (no a 1,2 GHz); Vivaldi a 2,4 y 5,8 GHz; colineal de dipolos a 2,4 GHz (con `factor_linea` 0,9); Yagi recta a 868 MHz,
    2,4 GHz y (con el haz por revisar) 5,8 GHz. No van: parches (el rectangular solo a 5,8 GHz; a 2,4 GHz la banda de ~36 MHz no
    cubre la ISM), Minkowski, circular, ranura (η 4 %), apilado, array, J-pole recta (−2 a −3 dB), J-pole de Koch a 5,8 y 1,2 GHz,
    COCO, Franklin a 5,8 GHz, flecha e Hilbert (ni siquiera en armónicos). Parches en RO4350B: η 89 % pero no adapta con 3
    simulaciones de centrado; sin masa bajo la alimentación (`masa=0`) empeora: el FR4 y su pérdida, no la masa, limitan al parche.
62. **El «va» de una Yagi hay que mirarlo con la dirección del haz** (`direccion_max`, φ 90° = hacia los directores): en la Yagi
    de Koch de iteración 1 el −21 dB corresponde a φ 270° (hacia atrás) y las configuraciones con el haz hacia delante dan −6,6 y
    −8,6 dB. `resumen_barridos.py` ya marca «haz atrás» y prefiere las que radian hacia delante.
63. **Panel**: el largo del brazo apenas mueve la resonancia (+4 % de largo baja solo ~1 %; a 5,8 GHz el 2×2 resuena a 4800 MHz con el
    tamaño por defecto, −17 %): el factor de malla `K_MALLA_FINA_PANEL` no vale igual en todas las bandas. Pendiente
    calibrarlo por banda.
64. **Bibanda 868 MHz + 2,4 GHz (07–08-11, solo simulación, fuera de la interfaz)**: tres herramientas que simulan en banda ancha
    (0,45–3,8 × f_baja) y miden el peor S11 en cada banda: `doble_banda.py` (cualquier tipo; **no** tiene `--solo-lista`: no se
    lanza para validar), `jpole_dual.py` y `rama_dual.py` (sí la tienen). Funcionan: **dos J-pole unidas** (`jpole_dual.py --modo
    union`: brazo corto y barra compartidos, brazos largos unidos por una tira en B.Cu con vías; `k2` 1, `sep2` 3, `a2` 0,9,
    `toma2` 0,25, `factor_adaptador` 0,95: −11,2 y −10,6 dB, η 63/87 %) e **IFA con segunda rama** (`rama_dual.py ifa x_largo_brazo=1.17
    k2=1 h2=0.6`: −11,7 y −10,8 dB, η 79/82 %). Son estrechas (los vecinos del punto caen a −8 dB). No funcionan: la J-pole en
    abanico (un adaptador, dos radiadores; −2,9 dB) y la J-pole unida con radiadores de Koch (−0,8 a −5 dB en ~40 simulaciones: a
    868 MHz el Koch no acorta, 152 mm frente a 144 mm recto, y cada ajuste que sube una banda baja la otra). El Sierpinski
    bibanda del dipolo llega a −8,5/−9,5 dB. `radiacion_bibanda.py` y `diagrama_bibanda.py` dan η, ganancia y diagramas en cada
    banda (los cuatro mejores irradian bien, η 63–89 %; la J-pole unida a 2,4 GHz tiene varios lóbulos porque la placa mide 1,7 λ).
65. **Errores de método de la tanda del 07–08-11**: (a) las distancias entre pistas de una variante deben superar el ancho de
    pista del tipo a esa frecuencia (a 868 MHz `ancho_pista` es 2,81 mm: un `sep2` de 3 mm dejó 0,19 mm de hueco, malla de
    0,07 mm y 78 min sin acabar una simulación); (b) matar una simulación a mano deja el `openEMS.exe` huérfano y el
    bloqueo `%LOCALAPPDATA%\antenas\gpu.lock` apuntando a un proceso muerto, y la cola espera para siempre; (c) con `--koch` el
    adaptador de la segunda J-pole se escalaba con el de la curva de Koch (un 35 % más largo): las referencias de una variante
    salen siempre del diseño recto de la misma frecuencia; (d) con `--centrar` el tamaño base cambia de un barrido a otro, así
    que el mismo punto puede dar −5,7 y −8,2 dB en dos barridos: comparar dentro de un mismo barrido; (e) `mantener_despierto.ps1`
    se para solo con frecuencia: relanzarlo con cada revisión de la cola.
66. **Resultados de una sola banda de la tanda** (en `docs/desarrollo/resultados_07-11.md`): llegan a −10 dB la J-pole recta a 868 MHz
    (hueco ×5 = 14 mm, `toma` 0,26: −12,9 dB, η 92 %), la J-pole de Koch a 1,2 GHz (`toma` 0,37, `factor_adaptador` 1,13–1,16:
    −10,6 dB), el parche rectangular con ranura a 5,8 GHz (−10,6 dB en toda la banda, η 60 %), la colineal de dipolos a 2,4 GHz
    (factor de línea 1,0: −12,7 dB; **0,9 empeora**, ya no hace falta) y la Yagi con boom a 5,8 GHz (−10,8 dB con el haz hacia delante;
    la mejor por S11, −17,7 dB, radiaba hacia atrás). No van: el parche circular (GPS L1 y 2,4 GHz: ≥ −5,9 dB, razón axial ≥ 6 dB;
    la alimentación por el borde no da polarización circular y el generador no varía la posición de la entrada), la J-pole recta
    a 5,8 GHz (la parte real se queda en ~20 Ω) y el parche en ranura en U.
67. **Más resultados de la misma tanda (08-11, GPU)**: llegan a −10 dB la IFA a 1,2 GHz (`separacion_toma` 6,7, `altura` 12,1,
    `ancho_pista` 1,9: −14,0 dB), la PIFA a 1,2 GHz centrada (−13,7 dB), el dipolo a 1,2 GHz (`largo_brazo` 43,5, `ancho_pista` 2,9:
    −14,4 dB), el bowtie (apertura 55°: −13,0 dB a 2,4 GHz y −11,6 dB a 5,8 GHz), el sleeve a 5,8 GHz (−17,9 dB, `alto` 8,5,
    `largo_masa` 10, `ancho_placa` 13), el Vivaldi a 5,8 GHz (**la aleta, no la apertura, mueve la resonancia**: `largo_aleta` 68,6 mm,
    `tasa` 4: −12,3 dB), la colineal de dipolos a 5,8 GHz (4 elementos, `factor_linea` 1,1, `ancho_brazo` ×1,05: −13,8 dB, η 50 %), la
    J-pole recta a 2,4 GHz (`hueco` 6 mm: −10,9 dB), el monopolo con **IPEX** a 2,4 GHz (**masa manual** `largo_masa` 25 / `ancho_placa`
    40: −14,6 dB; con la masa automática −6,9), el panel a 2,4 GHz (reflector a 0,125–0,163 λ: −10,1 dB) y la Yagi con boom a 5,8 GHz
    (`factor_reflector` 1,15: −16,4 dB, haz hacia delante). **La flecha de Sierpinski adapta con iteración 1** (−15,9 dB, η 93 %): lo que
    fallaba era la iteración 3. **La Yagi con boom de Koch de iteración 2 funciona a 2,4 GHz** con el haz hacia delante (−14,4 dB, η 81 %,
    `factor_reflector` 1,35, `factor_director` 0,76) aunque con 2,6 dBi. No van: Hilbert (−1,4 dB, pista de 0,2 mm), Minkowski en FR4
    (η 29 %), array de parches a 5,8 GHz (η 12 %), Franklin a 5,8 y 2,4 GHz, parche rectangular a 1,2 GHz (el centrado tardó 89 min).
    Los barridos con `--centrar` no son comparables entre sí (lección 65 d).
68. **Aligerado, plano de tierra y topologías nuevas (08-11)**: (a) los recortes de aligerado de la Yagi con boom casi no cambian nada a
    868 MHz (−8,6 dB en los dos casos, η 87 %) ni a 5,8 GHz (−12,0 frente a −13,3 dB), pero a 2,4 GHz con el margen por defecto bajan
    de −12,8 a −2,3 dB, suben la frecuencia un 7 % e invierten el haz (φ 270°): con `margen_aligerado` 6 mm da −6,0 dB con el haz
    delante; el panel aligerado a 2,4 GHz da −7,8 dB (sin recortes −10,1). Simular siempre antes de fabricar. (b) **Sin plano de
    tierra**: un parche de verdad no existe (la cavidad la forma la masa); una placa rectangular sin masa debajo es un monopolo de
    placa y a 2,4 GHz funciona (3 mm −12,9 dB η 99 %; 6 mm −10,0 dB con 260 MHz de banda) sin mejorar a la pista fina; el dipolo con
    brazos anchos tipo parche NO funciona ni recentrado (−6,7 a −1,6 dB): el bowtie es la forma buena. (c) Parche con parásito
    (−0,6 dB, η 7 %) y COCO (−4,1 dB, η 24–35 %) no van. (d) `herramientas/topologias.py` es un banco de pruebas con tres generadores
    (torniquete de dipolos cruzados para GPS L1 con un puerto vertical pasante y largos distintos para el desfase de 90°, ranura de
    λ/2 en la masa alimentada por microstrip, IFA de tres bandas): el puerto `pasante` necesita también las claves `borde` y
    `direccion` (sin ellas `simular` lanza `KeyError: 'borde'`); la ranura de largo λ0/(2√((εr+1)/2)) resuena un ~20 % alta.
69. **J-pole recta arreglada (08-11)**: el diseño por defecto adaptaba mal porque el hueco entre brazos era demasiado pequeño. Ahora
    `tipos.dimensionar('jpole', …)` multiplica el hueco escalado con λ por `JPOLE_HUECO` (×5 a 868 MHz = 14,1 mm, ×6 a 2,4 GHz = 6,0 mm,
    interpolado en log f) y pone la toma a `JPOLE_TOMA` = 0,26, salvo lo que esté en `fijos`; el largo del radiador sale de una
    calibración propia de la J-pole en `calibracion_estimaciones.json` (`calibrar_estimaciones.muestras_jpole`: los diseños por defecto
    simulados sin centrar, `V_jpole_defecto_*`; **si se regeneran, hay que simular de nuevo esos cuatro**). Resultado con los valores por defecto:
    868 MHz −15,4 dB, 915 MHz −10,1 dB, 1,2 GHz −9,7 dB, GPS L1 −11,8 dB, 2,4 GHz −12,0 dB (η 86–92 %); 5,8 GHz no se ha calibrado ni va.
    Dos fallos de método: (a) `factor_calibracion` se consulta con la frecuencia de la FÓRMULA, no con la simulada: con factores de ~1,25 la
    abscisa de los puntos de la calibración tiene que ser la de la fórmula (`f_x_MHz`); (b) cortar la salida de `barrido.py` con
    `Select-Object -First 1` mata el proceso antes de su `finally` y deja `gpu.lock` colgado: el siguiente barrido espera para siempre.
70. **Bibanda en la interfaz (09-11)**: `multibanda` = 1 en `jpole` (dos J-pole unidas) e `ifa` (segunda rama); código en `antenas/bibanda.py`,
    constantes de `jpole_dual.py`/`rama_dual.py` escaladas con `ancho_pista`/2,81 (banda alta fija en 2,4 GHz); `dimensionar` las aplica sin
    el hueco ampliado de la lección 69 y `ajustar` hace una sola simulación (sin `_ajustar_toma`). **El resultado depende de la malla**: paso
    1,012 mm −11,2/−10,4 dB (J-pole) y −11,7/−10,8 (IFA); 1,124 mm −9,0/−10,7 y −14,6/−3,9; 0,7 mm −9,9/−2,6 y −10,4/−6,9. Los «−11 dB en
    las dos bandas» de las pruebas del 07-11 eran un punto afortunado de la malla: antes de dar una bibanda por buena, simularla con 2–3 pasos.
    Revisión previa a la 0.3.0 (09-11): (a) al añadir un módulo que importe el núcleo (`tipos`), meterlo en `construir_web.NUCLEO` o la web
    no se construye; (b) cambiar `multibanda` debe redimensionar (`gui/app.py` `cambiar_param` y `web/app.js`, como `masa`); (c) con dos
    bandas `estimar_f` de la J-pole y la IFA va anclada a `bibanda` (la calibración de una banda daba un 10 % de error) y `dimensionar`
    parte del tamaño de una banda (`multibanda=0`) para no alargar la IFA dos veces. El bowtie de Sierpinski no tiene dos bandas (−8,5/−9,5 dB).
71. **PTFE, flex y hélice en flex (10-11)**: `materiales.SUSTRATOS` lleva los cuatro PTFE de JLC (`PTFE_JLC`: ZYF255DA 2,55, ZYF265D 2,65, ZYF300CA-C 2,94,
    ZYF300CA-P 3,0; tanδ 0,0016–0,0019; 0,65 / 0,76 / 0,9 / 1,52 / 1,65 mm (0,76 y 1,52 por el usuario, 16-11, sin confirmar; tolerancia de εr del datasheet ZYST en `Sustrato.er_tol`: 1,5–1,7 %); los nombres se generan, así que **no están en los catálogos de idioma** y salen en
    castellano: `i18n limpiar` no los toca porque no son claves) y «Flex PI 25/50 µm» (εr 3,3, tanδ 0,004, sin coverlay). Regla nueva `fabricacion.REGLAS`
    «JLC alta frecuencia y flex (0,1 mm)»; `consejos` avisa por sustrato. `simulacion.simular` usa 2 celdas en z si h < 0,4 mm (con 4, la celda de 12 µm
    hunde el paso de tiempo). Resultados: el parche en PTFE da η ~90 % (FR4 ~47 %) pero la banda sigue en ~33 MHz (S_parche_ZYF265D_165_24GHz y
    S_parche_ZYF300C_165_24GHz): el PTFE no ensancha. En flex de 50 µm, a 2,4 GHz: dipolo −14,8 dB, bowtie −17,3 dB, J-pole −10,3 dB (F_*_flex50_24GHz);
    a 868 MHz el dipolo −17,1 dB; una microstrip de 50 Ω no sirve en flex (0,06–0,12 mm). La J-pole de Koch en flex y la J-pole a 868 MHz tardan > 1 h:
    se pararon. **`herramientas/helice_flex.py`** (hélice cuadrifilar para GPS L1, hilos PEC en un cilindro, dos puertos por separado y campos combinados
    con ±90°): la razón axial es 0 dB en el cénit (simetría), 3–5 dBi circulares, pero R de entrada 2–15 Ω (D = 14 mm: 2 Ω; D = 32 mm, ¼ de vuelta,
    k 0,6: 1545 MHz, 14,6 Ω, tira de 100 × 13,5 mm). Con la malla de 1 mm es orientativo. La E de NF2FF es ~1e-10: los suelos de `np.maximum` deben ser relativos.
    Al matar un barrido a mano hay que borrar `%LOCALAPPDATA%\antenas\gpu.lock` y el siguiente toma el turno (lección 65 b).
72. **Bucle (`bucle`, 10-11)**: `antenas/bucle.py`; anillo (cuadrado o redondo) con la línea de 50 Ω a un extremo y el otro a masa por una vía, y un condensador en serie
    en el lado opuesto: elemento concentrado de openEMS (`CSX.AddLumpedElement(..., LEtype=1)` con R = 1/(ωCQ); `Antena.ajuste['condensadores']`, el hueco del
    condensador no cuenta para la malla). Funciona en GPU. **Trampa**: la impedancia en el conector incluye la línea de 50 Ω hasta el anillo (λ/4 a 2,4 GHz), que
    invierte Z: la «resonancia» que medí así (2341 MHz) era un artefacto; hay que quitar la línea (`puerto['largo_linea_mm']`) antes de buscar el cruce de X.
    f = 1/(2π√(L(C + 0,016·lado))) con L de Grover, ×1,04 a 868 MHz (5 simulaciones, ±4 %). Con C < 0,1 pF no hay condensador (`C_MINIMA_MONTADO_PF`) y
    `dimensionar` afina el lado. R de entrada 3–15 Ω (Rrad ~1,5 Ω) y η 40–55 % (domina el ESR del condensador): adapta solo con una red en L (`ajuste.redes_l` con la Z
    sin la línea): 868 MHz −25,6 dB y 9 MHz, 2,4 GHz −29,9 dB y 52 MHz. Sale con `ajuste` = 1 (red en π) por defecto.
73. **Segunda Yagi comercial de 2,4 GHz (`referencias/yagi_comercial_b.py`, 10-11)**: modelo leído de dos fotos (placa trapezoidal de 100 mm, de 49 a 35 mm; dipolo
    plegado de 7 × 40 mm: anillo cerrado abajo unido al reflector por una tira, y arriba una «]» unida por el lado de los directores —dato del usuario— con la
    barra de la línea suelta en la abertura; 3 directores de 6,8 mm en las dos caras con vías en el perímetro; reflector de 9 × 48 mm). **Ninguna de las cuatro
    lecturas resuena a 2,4 GHz con haz hacia delante** (resuenan a ~2,9–3,2 GHz con 0,8 mm y la «acopla» a 1,9 GHz con 1,6 mm; ganancia ~2 dBi): faltan datos
    (grosor del FR4, dónde está la vía o el acoplo de la alimentación y qué hace la tira al reflector). Pedir al usuario cotas con calibre y una foto macro.
74. **Verificar la malla (11-11)**: `simulacion.verificar_malla` (casilla en Simulación; siempre con `multibanda` = 1, paneles y arrays) repite con el paso ×0,85 y
    ×1,15. **Una antena normal también se mueve**: el monopolo recto de 2,4 GHz da −1,8 y −4,0 % (no es monótono con el paso: depende de cómo caen las
    líneas sobre los bordes), así que el 2 % de la guía no servía; umbrales 5 % de f y 5 dB de S11 solo si alguno queda por encima de −10 dB (de −25 a −15 dB no
    importa). Con dos bandas no se compara la f (es la del mínimo global). Una simulación sin ajuste con `multibanda` = 1 usaba el rango 0,6–1,4 × y no veía la
    banda alta: `simular_cli` ya usa 0,45–3,8 ×.
75. **Panel por banda (11-11)**: `directivas.K_MALLA_FINA_PANEL` es una tabla por frecuencia (868 MHz y 2,4 GHz 0,85; 5,8 GHz 0,696). **La misma estimación escalaba la
    disposición** (separaciones y líneas en λ0), así que cambiar K movía todo: el barrido de 5,8 GHz solo valía con la disposición antigua; `f_diseno_panel` la
    mantiene con el K de 2,4 GHz y `estimar_f_panel` (K por banda) solo da el brazo. **Antes de tocar K, repetir el barrido con la K nueva ya puesta** (brazo y
    disposición cambian juntos). A 5,8 GHz el S11 es caótico con el largo del brazo (−1,4 a −10,5 dB entre 5,4 y 7,2 mm) y depende de la malla: brazo 6,6 mm da
    −10,5 dB y `verificar_malla` lo marca «sensible». Con `ajustar = False` la simulación usa la malla automática y el panel resuena un 20 % alto (2,4 GHz) o da
    −9 dB (5,8 GHz): la calibración vale para el paso al 90 % que fija `ajustar` (lección 52). A 868 MHz la placa de 383 × 283 mm sale de lo razonable (~30 min por punto).
76. **Bibanda no robusta (11-11)**: `herramientas/robustez_bibanda.py <ifa|jpole> CONSTANTE=v,…` (cambia en memoria las constantes de `bibanda.py`, simula con 3 pasos de
    malla y pide ≤ −8 dB en las dos bandas con todos). IFA de dos ramas (12 puntos) y J-pole unida (6 puntos): **ninguno cumple** (mejores −6,8 y −1,2 dB); informe en
    `docs/desarrollo/bibanda_robustez.md`. Mover las constantes no arregla la dependencia de la malla. Decisión del usuario (11-11): se deja `multibanda` en la interfaz con el aviso (`problemas.py` cita las 18 variantes).
77. **Red en L del bucle (12-11)**: `simulacion.ajustar` calcula la red (`ajuste.mejor_red_l`: todos los valores E24, serie Z1 + derivación Z2/Z3, con la Q y la línea entre
    componentes), la guarda en `red_L` (parámetro extra, no `Parametro`; la interfaz lo borra al cambiar cualquier parámetro) y la **aplica por circuito**
    (`aplicar_red_bucle`, también al simular un diseño con `red_L`): la FDTD con elementos concentrados falla con C ≥ ~2 pF (derivación en cortocircuito) y L pequeñas
    (inestable); `ajuste.montar_red(..., elementos=True)` queda por si se arregla. **La clave de la caché de `simular` no incluía los condensadores/bobinas ni `puentes_sim`**
    (mismo cobre, otro valor = resultado de otro): ya los incluye. Anillo redondo: `bucle.CALIBRACION_REDONDO` (750–1224 MHz) y `LADO_MIN_REDONDO` = 16 mm;
    `herramientas/calibrar_bucle.py` (el anillo sin red, resonancia por reactancia nula quitando la línea). Detalle en `docs/desarrollo/roadmap/fase2.md` (F2.6).
78. **Sustrato de 4 capas (F3.5, 12-11)**: `materiales.SUSTRATOS['FR4 JLC 4 capas 1,6 mm']` (`Sustrato.capas` = 4, `h_ref` 0,2104 mm, `h_linea`, `z_masa`; apilado JLC04161H-7628, εr 4,4;
    fuente un gist que transcribe la calculadora de JLC: **comprobar en la calculadora antes de fabricar**; la web de JLC da 4,6 para el prepreg). Solo con antena integrada de la familia
    monopolo (`tipos.generar` lanza `ValueError` si no); la línea de 50 Ω sale de ~0,4 mm (usar `s.h_linea`, no `s.h`, al calcular su ancho). `simulacion.simular`: dieléctrico entero, masa (el `B.Cu`
    del modelo) en `z_masa`, puerto y vías desde ahí, 2 celdas en z en el prepreg; la caché solo cambia con 4 capas. `exportar`: In1.Cu, In2.Cu y B.Cu llevan la misma masa (`_inferiores`), bloque
    `stackup`, Gerber con las capas interiores. **La conexión del SMA de canto sobre 0,2 mm de dieléctrico no está modelada** (su pad de ~2 mm sobre In1.Cu sería una capacidad grande): con 4 capas, «Pad de RF».
79. **Colineal modular (15-11)**: `colineal_dipolos` con `modular` = 1 y `encaje` 0/1/2 (`dipolos._colineal_modular`): devuelve la cadena entera (lo que se simula y se muestra) con `Antena.modulos` = [inicio, módulo × (N−2), final], cada una otra `Antena` (cobre a 0,5 mm del canto, aperturas de máscara en `Antena.mascara_abierta`, `puerto['conector'] = conector.SIN` en las que no llevan SMA, pad GND en la tira de masa). `exportar.exportar_todo` exporta cada placa en `modulos/<nombre>` (Gerber, KiCad, DRC) y `web_api.exportar` las mete en el zip. **El dipolo va cerca del canto de abajo (`y_d`), no en el centro**: con el dipolo centrado la línea sobrante tras el último dipolo (un tramo abierto de λg/2) bajó η de 62 a 47 %. Resultados y límites (FR4: tope de 4 módulos; la unión soldada no está simulada) en `docs/desarrollo/colineal_modular.md`. Los barridos se lanzan con `herramientas/barrido.py colineal_dipolos "2,4 GHz" modular=1 elementos=4`.
80. **Ideas de antenna-forge (16-11)**: (a) `barrido.py --modo bayes` (`antenas/optimizacion.py`, GP + EI en numpy, determinista con `--semilla`): en continuos se dan mín y máx (`alto=x0.8,x1.2`), en discretos la lista; **ya no hace falta la rejilla**. (b) `antenas/hilos.py`: método de momentos de hilos finos paralelos (Pocklington, triángulos y **Galerkin**: con pulsos o con triángulos y colocación en puntos la impedancia no converge, X pasa de −1600 a −67 Ω al refinar; verificado: λ/2 con radio 0,001 λ da 86 + j46 Ω, resonancia a 0,476 λ). `herramientas/preseleccion_hilos.py yagi` acota `factor_reflector`, `separacion_*` y `factor_director` de `yagi_boom` en ~10 s **en el aire**: sin FR4, sin pista de alimentación, así que acota el barrido, no sustituye a openEMS. (c) `pruebas/test_verdad.py` (libro: Hammerstad, cavidad del parche, λ del dipolo y del monopolo) y `herramientas/verdad.py` (openEMS, fuera de la CI; el monopolo con masa de 40 mm da ~2,5 dBi, como un dipolo, no los 5,2 del ideal). (d) `docs/ESTADO_REAL.md` sale de `herramientas/estado_real.py`; **al cambiar `problemas.ESTADO` regenerarlo** (`pruebas/test_estado_real.py` falla si no). (e) MATLAB R2025b está instalado y desde el 16-11 **con Antenna Toolbox, RF PCB Toolbox, RF Toolbox, Phased Array y DSP** (antes no): ver la lección 81.
82. **Sustrato personalizado (16-11)**: «Personalizado…» en el selector de sustrato (escritorio y web) con εr, tanδ y grosor. No hay tabla nueva: el **nombre lleva los valores**
    («Personalizado (εr 2,65; tanδ 0,0019; 1,65 mm)», `materiales.nombre_personalizado`) y `tipos.sustrato` → `materiales.sustrato_por_nombre` lo reconstruye, así que viaja igual por
    `diseno.json`, el trabajo de simulación y la web sin tocar nada más. Rangos: εr 1–20, tanδ 0–0,2, grosor 0,02–6 mm (`LIMITES_PERSONALIZADO`); siempre 2 capas. El formato del nombre
    tiene que ser idéntico en `web/app.js` (`nombrePers`/`RE_PERS`). `Sustrato.er_tol` (5 % por defecto, 1,5–1,7 % en los PTFE de JLC por su datasheet) manda en «Analizar tolerancias».
84. **Vista 3D (16-11)**: `antenas/vista3d.py`, `figura(antena, h_mm, explosionada=False, diagrama=None)` (Plotly `Mesh3d`): FR4 con grosor y cantos, cobre F.Cu/B.Cu, vías, conector, reflector con sus hilos,
    uniones de una antena modular (líneas rojas) y, explosionada, cada placa de `Antena.modulos` por separado con su cantidad. Con `diagrama=(theta, phi, d)` añade la superficie del diagrama centrada en la placa
    (mismas coordenadas que la simulación: θ desde +Z, φ desde +X) y la flecha del máximo; es lo que se ve en Simulación (sustituye a `graficas.diagrama_3d`, que queda sin uso en la interfaz).
    El grosor se exagera a ≥ 1,2 % del lado mayor (se dice en el título) y la cámara se aleja con la relación de aspecto. En Diseño: conmutador 2D/3D y casilla «Explosionada» (`gui/app.py` → `pintar_diseno`, que sustituye
    a las tres llamadas a `vista.figura_plotly`). **Un generador nuevo con placas no coplanares (diedro, esquina) tendría que devolver cada placa con su posición y giro**: hoy `_placa` solo desplaza en Y. Sin web todavía
    (la web dibuja en SVG propio). Verificado en el navegador con figuras HTML sueltas, porque en la sesión de Claude Plotly no carga dentro de NiceGUI (lección 49: 403 a los módulos ESM; desde el 24-11 `herramientas/lanzar_app_claude.py` lo resuelve).
83. **Colineal con bowtie (16-11)**: `colineal_dipolos` con `forma` = 1 (`dipolos._brazo_colineal`): cada brazo es un triángulo con la punta (ancho `ancho_brazo`) en la línea y el
    mismo ancho que la U (2·(`separacion_patas` + `ancho_brazo`/2)) en el extremo, en vez de barra y dos patas; sirve en una placa y en modular. `estimar_f_colineal_dipolos` multiplica por
    `K_BOWTIE_COLINEAL` = 0,9 (sin calibrar, como el 0,79 del dipolo bowtie con 70°: este triángulo es de ~41°); el largo por defecto sale ~10 % más corto (25,0 frente a 27,8 mm a 2,4 GHz en FR4)
    y hay que centrar con `--centrar`. DRC de KiCad limpio a 868 MHz y 2,4 GHz, en una placa y modular. Simulado: ver `docs/desarrollo/colineal_modular.md`.
    `forma` = 2 es el Sierpinski (`g.sierpinski(iteracion_s, 2·ancho, largo, cuello_s)`, vértice en la línea; `K_SIERPINSKI_COLINEAL` = 0,85 sin calibrar): huecos triangulares en el brazo; a 5,8 GHz con
    iteración ≥ 2 los huecos bajan de 0,6 mm. **Topología**: con `conexion` = 0 (por defecto) los dipolos van en SERIE sobre la línea (el vivo F.Cu sigue por todos y tramos de λg los ponen en fase).
    `conexion` = 1 es la **ALTERNADA** (`dipolos._colineal_alternada`, pedida por el usuario el 16-11): array de dipolos bowtie con los brazos **transversales** a la línea (cada uno es el `dipolo_bowtie`
    antipodal: un triángulo a cada lado, en cada cara; `_brazo_transversal`, `apertura` 50°), a λg/2 (a la frecuencia que da el tamaño de los brazos, `tipos.estimar_f` → la del `dipolo_bowtie`, no la fórmula
    cruda) y con los brazos cambiados de cara en cada dipolo (el derecho en F.Cu y el izquierdo en B.Cu, y en el siguiente al revés): el siguiente es el espejo respecto al eje, la corriente del dipolo se invierte, y el
    retardo de λg/2 lo compensa. El vivo (F.Cu) y la masa (B.Cu) son tiras continuas: **sin vías**. Es un array de dipolos en paralelo: el haz sale perpendicular a la placa (±Z), no omnidireccional.
    La primera versión (brazos a lo largo de la línea, que se solapaban con los del vecino y quedaban como una estrella) se descartó. Solo con bowtie o Sierpinski (con `forma` = 0 dibuja bowtie y avisa) y en una
    placa (sin módulos todavía): 21 × 128 mm a 2,4 GHz con 4 dipolos. Simulada el 16-11: adapta en FR4 y PTFE, pero la estimación del dipolo bowtie daba λg/2 un 40 % corto (haz tumbado en FR4); corregida con `dipolos.f_alternada` (0,85·c/(4·L·√εr)); repetidas en la cola `0018a1–3` (`docs/desarrollo/colineal_modular.md`). Variantes posibles con vías (no hechas): cruzar la línea en
    cada nodo (como COCO) con dipolos idénticos, eléctricamente equivalente a esta; o brazos coplanares con una vía a masa que alterna de lado.
    `herramientas/imagen_colineal.py` dibuja las tres formas (`salidas/_vistas/colineal_formas.png`).
86. **Inclinación del haz (array alimentado en serie con inclinación fija, 16-11)**: `colineal_dipolos` con `inclinacion` τ (°, −30…30; positivo = hacia el extremo lejano al conector) alarga o acorta
    los tramos de línea con `dipolos._factor_inclinacion` = √εeff/(√εeff − sen τ) (separación d = λ0/(√εeff − sen τ), λ0/2 en la alternada; `εeff` de la microstrip, **sin calibrar**: los dipolos se
    acoplan y la línea real no es ideal). Sirve en serie, alternada y modular. Estudio encolado el 16-11 (`0018b1–6`: alternada bowtie/Sierpinski en FR4 y PTFE, N = 4 y 8, y en serie con U y bowtie): mirar si
    `direccion_max` se mueve con τ y cuánto pierde la ganancia; resultados en `docs/desarrollo/colineal_modular.md`.
87. **Array de dos dipolos con línea de retardo (`array_fase`, 17-11, sin validar)**: `antenas/arrays_fase.py`. Motivo: el estudio de `inclinacion` (lección 86) salió mal porque los dipolos de la colineal se acoplan por la línea
    común y al cambiar la separación se descentra todo (S11 −1…−8 dB, ángulos que no siguen la fórmula). Aquí cada dipolo bowtie (el antipodal de `dipolos.generar_dipolo` girado 90°, eje Y, colineales) cuelga de su propia línea
    de 50 Ω: conector → línea → transformador λ/4 de 35,4 Ω → T → dos ramas iguales; la rama con retardo lleva un meandro de ΔL = |desfase|/360·λg. Desfase > 0 retarda al dipolo de arriba y el haz va hacia +y
    (sen τ = Δφ·λ0/(2π·d)). La estimación de f es la del `dipolo_bowtie` suelto (hay que centrar con `--centrar`). Solo 2 elementos. **Primera simulación (FR4, boom de 30 mm): no adaptaba (−2,4 a −3 dB, η 45 %)**; en CPU (brazo 14 mm, apertura 50°) el boom de 17 mm da −15 dB a 2521 MHz, el de 22 mm −23 dB a 2359 MHz y el de 12 mm −9,5 dB: por defecto boom de 20 mm y `K_ARRAY_FASE` = 0,75 (brazo 14,1 mm en FR4). No hay vías ni cruces. Repetidas con eso (`0040`/`0041`: FR4 y PTFE, desfase 0, 40, −40, 80°).
88. **Retardo de fase en el panel 2×2 (`panel_dipolos`, `desfase` y `plano_desfase`, 17-11, sin validar)**: un meandro de PSL (la misma tira en las dos caras) en el tramo vertical de 100 Ω de los dos dipolos de un lado
    (`directivas.generar_panel_dipolos`, `stub`); ΔL = |desfase|/360·λg(100 Ω sobre h/2). `plano_desfase` 0 = columnas (+x con desfase positivo; plano de los brazos, como la elevación de una sectorial vertical), 1 = filas
    (+y). `info['inclinacion_estimada_grados']` da sen τ = Δφ·λ/(2π·d). Solo en el 2×2 (el 4×4 avisa). Se simula con `herramientas/barrido_panel.py 2 2 18.2 <etiqueta> desfase=40,plano_desfase=0`. **Simulado (17-11): no inclina el haz** (0–9° con ±40°, con y sin vías; sin vías adapta 2,5–3,6 dB mejor); lo mismo `array_fase` (lección 87). Ver `colineal_modular.md`.
89. **Colineal con U de Koch (orma = 3, 17-11)**: patas de la U como curvas de Koch (iteracion, muescas hacia fuera). Con largo_brazo/3^iteracion < ancho de pata + 0,6 mm las muescas se funden (bloque macizo, DRC de distancia, lección 14): el generador avisa. Iteración 1: placa −18 %, +35 mm de ancho, S11 −9,8 dB. Detalle en colineal_modular.md.
90. **Colineal con línea plegada (linea_plegada = 1, 17-11)**: un bucle en «C» en el tramo libre entre los brazos de dos dipolos (dipolos.generar_colineal_dipolos; m 2,5, gb = w50 + 1,5) los acerca de 0,64 a 0,45 λ0: placa −28 %, −19,7 dB y sin lóbulos de rejilla. **Lo que calculé antes (6–10 %) era corto**: acercar los dipolos también baja la pérdida de la línea de FR4. Un colineal con dipolos a más de λ0/2 da 6–8 lóbulos iguales: mirar el diagrama completo (herramientas/patrones_colineal*.py), no solo direccion_max. Una placa y en serie; en módulos y alternada no. Detalle en colineal_modular.md.
91. **Carcasa 3D (21-11)**: `antenas/carcasa.py`. **Interfaz (23-11)**: los controles (material, pared, cierre…) viven en la tarjeta «Carcasa 3D» de **Diseño** (`car_ctl`); Simulación y Fabricar solo muestran `carcasa.resumen`, y Fabricar genera el STL. La vista «Carcasa» del selector 2D/3D/Carcasa (`antenas/vista_carcasa.py`, `carcasa.montada` = piezas en su sitio con la placa en z = 0) dibuja montada, abierta o explosionada; no va en la web (shapely ≥ 2.1). La geometría son prismas por capas (suma y resta de polígonos de shapely entre cortes de z) triangulados con `constrained_delaunay_triangles` (shapely ≥ 2.1: no vale en Pyodide, así que sin web); las caras horizontales son la diferencia con la capa vecina y las verticales salen del contorno, con T-junctions que los laminadores aceptan. `bloques()` da la misma carcasa como cajas dieléctricas de caras rectas (sin labio, reborde ni orejetas) para `entorno`. **Ajustar con carcasa**: `simulacion.ENTORNO_FIJO` (función antena, h → bloques) la pone `simular_cli` y `simular` la aplica a cualquier antena sin entorno propio, así llega a todas las iteraciones de `ajustar` sin tocar sus ocho llamadas a `tipos.generar`; solo vive en el proceso de la simulación. El efecto (f con y sin carcasa, con la misma malla) sale de `efecto_entorno(..., bloques=)` y va en `resultado.json['carcasa']`. Un dipolo de 2,4 GHz baja un 4,8 % dentro de 1,6 mm de PLA. Los valores de εr y tanδ de los materiales (PLA, PETG, ABS, ASA, PC, PA12, PA6 y los -GF) son típicos de hoja técnica, sin medir; elleno < 100 % los mezcla con aire (propiedades: εr_ef = (f·√εr + 1 − f)²). Sin CF/grafito/ESD (conductores). **Frecuencia**: la tabla es a 2,4 GHz (F_REF); propiedades(c, f_Hz) aplica una tendencia GENÉRICA (εr +3 %/década hacia abajo, tanδ ∝ f^0,3; K_ER_DECADA, N_TAND) acotada a 0,3–6 GHz; ENTORNO_FIJO recibe ahora (antena, h, f_centro). No encontré medidas de estos filamentos a 868 MHz (búsqueda del 22-11: la bibliografía da εr 2,5–3,0 para PLA/PETG/ABS hacia 500 MHz, PA más alta, tanδ 1e-3–1e-2, y la εr efectiva depende mucho del relleno: ABS 2,5 al 100 % frente a 1,36 al 10 % a 2,4 GHz), así que es una suposición y la interfaz avisa de que hay que medir cada material. Los parámetros van en `diseno.json['carcasa']`, no son `Parametro`. **Cierre** (`fijacion`: rosca, tuerca, inserto, adhesivo; `tornillo`: M2, M2.5, M3; medidas en `carcasa.TORNILLOS`): `bloques()` mete las orejetas (plástico) y el metal como cajas PEC de sección cuadrada; `simular_cli` simula una vez más con `carcasa.sin_metal` para separar el efecto de los tornillos. Monopolo recto de 2,4 GHz, PLA de 1,6 mm, sin ajustar: sin carcasa 2505 MHz, pegada 2388, con orejetas y sin metal 2339, tornillo autorroscante M2 2325 (−0,6 % por el metal), con tuerca 2318 (−1,0 %); ajustado con tuerca converge en 4 iteraciones. Las orejetas pegadas a la esquina de la placa pesan más (−2 %) que el metal. Longitud del tornillo supuesta (la caña llega al fondo del agujero ciego, al inserto o a la tuerca).
92. **(Actualizado el 22-11: el cupón C usa stubs abiertos medidos en S11, no anillos; ver el final de esta lección y docs/desarrollo/plasticos.md.) Medir plásticos con el cupón C (21-11)**: `cupon/generar_cupon.py C` (anillos del cupón A con recuadro de la muestra y 4 agujeros M3; la masa lleva un recorte de 8 mm en las esquinas porque el DRC exige distancia a los NPTH) y `antenas/plastico.py`. El solver 2D es de volúmenes finitos con SOR rojo-negro (sin scipy: no está en los requisitos): da εeff al 0,3 % de Hammerstad y la fracción de energía de cada material; εeff(εr de la muestra) se ajusta con un polinomio de ln εr a 7 soluciones (`_curva`) y la bisección va sobre él (la incertidumbre de `medir` resuelve ~35 secciones, ~12 s: en la interfaz va con `run.io_bound`). La εr sale del cociente (f_vacío/f_cargado)² = εeff_cargado/εeff_vacío con el FR4 del diseño como dato; la tanδ de 1/Q_c − 1/Q_v = Δq_FR4·tanδ_FR4 + q_muestra·tanδ_muestra, con Q propio = Q_L/(1 − |S21|). Hipótesis: muestra plana que cubre anillo y línea, modo cuasi-TEM, anillo igual en vacío y cargado. El material «Personalizado» de la carcasa guarda εr y tanδ en `diseno.json['carcasa']`. `cupon/simular_anillo.py --muestra` (ahora con GPU: en CPU un anillo tarda > 1 h, en GPU ~3–5 min) valida contra openEMS 3D; el resultado está en `docs/desarrollo/plasticos.md`. **El modelo 2D sin corregir sobreestima la εr (+8…+16 %)**: no ve los huecos de acoplo del anillo. `CORR_3D['R2G4']` (Δobs = Δmod·(c0 + c1·t + c2·Δmod), ajustado a 7 casos) la deja a ≤ 1 %, también en un caso fuera del ajuste; solo vale para R2G4, εr 2–10 y t 1,5–4,5 mm (`RANGO_CORR`), y los mismos coeficientes están en `js/plastico.js` de Chirptenna VNA (test de contrato en los dos repos). Al añadir un anillo o cambiar su geometría, simular una malla de casos y reajustar. **R868 (22-11)**: el «no hay pico» era un artefacto: openEMS paraba por su criterio de fin (1e-5) antes de que el anillo, poco acoplado, resonara; con simular_anillo.py --fin 1e-9 --pasos 3000000 (40 min) sale una joroba ancha de −30 dB a 890,6 MHz entre dos ceros que con PLA se desplaza un 46 % más que el modelo (κ 1,46): no sirve para medir plásticos, sin calibrar. En cualquier resonador poco acoplado, bajar --fin y mirar que el S21 sea un pico. `herramientas/i18n.py` tiene `carcasa` en `DATOS`. El asistente de la interfaz está en Medir (`tarjeta_materiales`, `calcular_plastico`, `subir_s11`). **STUBS (22-11)**: los NanoVNA normales llegan a 900 MHz, así que el cupón C ya no usa anillos: son tres stubs abiertos (S43/S59/S86 = 43/59/86 mm del borde, `plastico.STUBS`) medidos en S11 (`resonancias_stub`: cruces de X por cero con pendiente +, con su R); `cupon/simular_stub.py` los simula en 3D en 12–25 s (el modelo incluye el pad y la transición del SMA); `CORR_3D['STUB']` (4 coeficientes, el último por modo) deja la εr a ±1,1 % rms en 42 casos; `er_fr4_stubs` quita la longitud eléctrica del conector con la recta 1/f frente al largo; la tanδ sale de la R en la resonancia (ΔR de décimas de ohmio: no validada, solo > ~0,03). La FDTD da un εeff +3 % sobre el cuasiestático: el valor absoluto del FR4 no vale a mejor de ±3 %. El solver admite muestra estrecha (`ancho`; 24 mm basta) y una cubierta (`cub`, el pisador descartado). Los anillos del cupón A y sus funciones (`er_fr4`, `CORR_3D['R2G4']`) siguen, pero el R868 es inservible como sensor.
93. **Tipos planares nuevos (23-11, `antenas/planares.py`)**: dipolo plegado, Moxon, log-periódica, ranura, espiral, torniquete (simulados el 23-11: −5,9 a −22,7 dB, ver `problemas.ESTADO` y `docs/ESTADO_REAL.md`) y, sin simular, `monopolo_uwb` (disco de Ray: f baja = 72 GHz·mm / altura), `parche_cp` (parche cuadrado con dos alimentaciones por borde y un meandro λg/4 en una rama; `sentido` lo espeja en x), `array_serie` (parches a `paso` × λg unidos por línea estrecha, alimentados por abajo) y `antena_siw` (guía de vías de `ancho_guia`; f de diseño = 1,35 × la de corte; ranuras alternadas a λg/2; ~200 vías en `Antena.vias`). Para añadir un tipo aquí: entrada en `planares.TIPOS`, `generar_*` y rama de `estimar_f` (que recibe además `h`), `TipoAntena` en el bucle `_t4/_t5` de `tipos.py`, `GRUPO_AJUSTE`, `ESCALABLES`, `guia.TIPOS/AYUDAS`, `problemas.ESTADO/FIJOS`, miniaturas, i18n (`actualizar` y traducir en/fr/de) y los README. **Sin simular los cuatro últimos**: las constantes `K_UWB`, `K_PARCHE_CP`, `K_SERIE`, `K_SIW` son 1,0 sin calibrar; el torniquete adapta pero no es circular (razón axial 12 dB). La rectenna no se hizo (diodo, no S11). HF aparcado.
94. **Optimización de los planares y Yagis nuevas (24-11)**: (a) **torniquete**: con alimentación en paralelo la razón axial no baja al subir `asimetria` si se recentra el largo (12,2 dB con 0,08, 13,0 con 0,20); la bajada que se vio antes era el diseño desadaptado. Para circular hace falta un retardo real (línea λ/4 a un dipolo o desfase espacial). (b) **Moxon**: la R de entrada queda en 15–25 Ω; `z_transformador` (λg/4, 22–40 Ω) no la arregla (−5,6 dB). (c) **Espiral**: a R 13 mm trabaja pegada a su corte (Z entre 5 y 340 Ω); con ×1,9 (27,7 mm) el haz es circular (AR 0,9 dB, RHCP hacia +z y LHCP hacia −z, η 86 %, 3,1 dBi) pero queda reactiva (40 − j52 Ω): **una L en serie de 3,3–3,6 nH en el conector da −19,6 dB en toda la banda de 2,4 GHz** (`herramientas/espiral_l.py`, por circuito sobre la Z simulada, con Q 40; sin comprobar con FDTD ni medida). **Integrada (24-11)**: `espiral` lleva `bobina_nH` (3,5 por defecto, escala con λ) y `K_ESPIRAL` = 2,375 (radio 28 mm a 2,44 GHz); `simulacion.aplicar_bobina_serie` la pone por circuito tras la FDTD (Z 42,9 − j2,1 Ω, banda −10 dB de 1677 a 3036 MHz, AR 1,5 dB). La caja de la placa a 868 MHz sale de 162 mm. (d) `herramientas/barrido.py` acepta `x1.3` en los barridos de rejilla y `--sustrato`. (e) **`yagi_cruz`** (`tridimensional.generar_yagi_cruz`): placa horizontal con ranura de h + 0,2 mm desde el frente hasta justo después de su dipolo, placa vertical (la misma Yagi girada, `giros [(1, -90)]`, boom a h + wb/2 + 1,5 mm sobre la horizontal) que entra por delante; dos puertos, `info['sin_simulacion']`. **`yagi_bibanda`** (`directivas.generar_yagi_bibanda`): los directores de la banda baja van más allá del final de la línea (en F.Cu cruzarían la pista) y se apartan de los de la alta. **Simulada el 24-11 (`doble_banda.py`): la banda baja no adapta** (−1,7 dB en 9 variantes; la alta sí, hasta −20,5 dB): con el dipolo bajo a media línea y el alto al final, el tramo que sigue hace de stub en paralelo sobre el bajo. Una bibanda en línea común necesita el dipolo alto antes que el bajo, o una trampa. `yagi_cruz` sigue sin simular (dos puertos). (f) **Placa B del cupón en 3D** (`cupon/simular_placa_B.py`): si la masa de la alimentación simulada no llega hasta donde empieza el B.Cu (0,5 mm del borde), queda una ranura de masa bajo el conector y la resonancia sube un 40 %; corregido el 24-11. Los vecinos no explican el S30 (+2,1 %).
85. **Antenas de varias placas no coplanares y hélices (16-11, sin validar)**: `antenas/tridimensional.py` (`diedro`, `reflector_esquina`, `helice_normal`, `helice_cuadrifilar`),
    `antenas/pose.py`, `Antena.placas3d` (placas con pose), `Antena.hilos3d` (hilos) y `Antena.cobre_sim` (cobre continuo en la simulación y con 0,5 mm al fabricar); las placas a fabricar van en
    `Antena.modulos` y se exportan una a una. **Una lámina PEC de grosor cero girada desaparece de la malla de openEMS sin avisar** (V a 5°: −1 dB en vez de −25): el cobre de una placa girada es una
    losa de una celda (`simulacion.simular`, clave de caché `placa3d_losa`). Giros de CSXCAD: `AddTransform('RotateAxis', eje, grados)`, mano derecha, grados (no `Rotate_X`). La cuadrifilar no se simula
    desde la interfaz (`info['sin_simulacion']`). Detalle y resultados en `docs/desarrollo/tridimensional.md`; hay que centrar, simular en GPU y medir.
81. **MATLAB como segundo motor (16-11)**: `antenas/simular_matlab.py` lleva la placa (cobre de F.Cu y B.Cu como anillos, contorno, FR4, alimentación vertical de 0,5 mm en el
    arranque de la línea) a un `pcbStack` y lanza `matlab -batch "verdad_caso(...)"` (`herramientas/verdad_caso.m`; resultados en caché `%TEMP%\antenas_matlab\<hash>`).
    `disponible()` solo mira que exista `toolbox\antenna\antenna\dipole.m` (arrancar MATLAB tarda ~20 s); `no_soporta` rechaza modulares, reflector, entorno, vías, puerto
    coaxial y sustrato de 4 capas. Interfaz: selector «Motor» (openEMS / MATLAB / openEMS + MATLAB) en Simulación; `simular_cli` con `motor`; en «ambos» MATLAB simula la
    antena ya ajustada por openEMS y las curvas van en `datos.npz` (`f_matlab`, `s11_matlab`, `zin_matlab`, `d_matlab`) y el resumen en `resultado.json['matlab']`.
    Con solo MATLAB no hay ajuste, ganancia ni eficiencia (`null` en el JSON, «—» en la interfaz). **Resultados** (`herramientas/verdad_matlab.py [tipo…] [--malla-mm]
    [--f-ini --f-fin --puntos]`, compara con `salidas/_verdad/verdad.json`; fuera de la CI): dipolo y monopolo coinciden en directividad (−0,2 y −0,3 dB), pero MATLAB resuena un
    +5,3 % y +8,6 % alto con malla de 2,5 mm (el dipolo baja a +3 % con 1,2 mm: openEMS con malla normal sale ~2 % bajo, lección 4); el **parche no concuerda**: 2,6 dBi frente a
    6,2 (resonancia +2,2 %) con 2,5 mm y con 1,5 mm no acabó en 1 h (matriz densa demasiado grande), así que la directividad de MATLAB en parches no es fiable. Tolerancia
    de la comparación: 5 % en f y 1 dB en D. Es un contraste, no una medida. **RF PCB Toolbox probada (16-11)**: `PCBWriter(pcbStack)` + `gerberWrite` saca un zip con `.gtl`, `.gbl`, `.gto` e informe de taladros, **sin contorno, máscara ni fichero de taladros** (en pulgadas): no sirve para pedir a JLC, el exportador del proyecto es mejor. `pcbComponent` (vías, FEM, `EdgeFeed`, `PCBReader`/`gerberRead` para importar Gerber) con `EdgeFeed` en el parche tardó 584 s para 9 puntos (MoM, malla 2,5 mm) y dio S11 −5,7 dB en el borde bajo del barrido (resonancia por debajo de 2300 MHz, −8 % frente a openEMS; con `pcbStack` salía +2 %): el parche en MATLAB cambia según el modelo, no es fiable. `pattern` de `pcbComponent` no acepta los mismos argumentos que el de `pcbStack`. Sin probar: FEM y `PCBReader`.
95. **Red de la hélice cuadrifilar (28-11)**: `herramientas/red_cuadrifilar.py` simula la QHA con dos puertos (`helice_flex.simular_helice`, ~20 s por puerto en GPU) y `antenas/red_cuadrifilar.py` (circuito puro) diseña la red. Con D 32 mm y ¼ de vuelta (`k` 0,59) cada dipolo da 15,05 + j5,23 Ω a 1575,42 MHz; con un **híbrido de 90° ideal** y ramas iguales la S11 del receptor es buena aunque los dipolos no lo estén (lo reflejado va al puerto aislado), así que la red L (1,8 nH en serie junto al dipolo + 3,0 pF en derivación, E24, Q 40/150) mejora la **potencia que llega a la antena** (0,71 → 0,96), no la S11. `helice_cuadrifilar` usa esos valores por defecto (`sentido` −1 = RHCP en el modelo; con +1 sale LHCP) y `K_QHA` = 0,586 solo vale para ese diseño; con otro D hay que recalcular (el aviso del tipo lo dice). **Es de solo RX**: se mira la ganancia RHCP hacia el cielo (2,9 dBi en el cénit, 2,1 a 60° de elevación), el ruido que añade la red (0,19 dB) y el desajuste (±3 % en el brazo = 0,8–1,5 dB; ≥ 0,9 de eficiencia en 27 MHz); `herramientas/red_cuadrifilar.py --centrar` centra `k` y `--sin-tolerancia` salta las cuatro simulaciones del desajuste. Con D grande o más vueltas el brazo no resuena en L1 (`ValueError`: no llega a dar la vuelta). **Carcasa** (`herramientas/carcasa_helice.py`, `helice_flex.py` con `pared`/`holgura`/`er`/`tand`: tubo con base y tapa): PLA de 1,6 mm a 1 mm de la tira baja la resonancia un 6,3 % (a 0,2 mm −16 %, a 4 mm −3,4 %); con malla de 1 mm sale 2–4 puntos más, usar 0,6 mm. Con D 32 mm el brazo no se puede acortar tanto (no llega al ¼ de vuelta): en carcasa, D ≈ 28 mm (k 0,545; `red_cuadrifilar.py D=28 pared=1.6 holgura=1 er=2.715 tand=0.0071 --centrar`). **Híbrido impreso (28-11, `herramientas/hibrido_cuadrifilar.py`, simulado)**: acoplador de ramas en FR4 de 1,6 mm (serie 35,4 Ω = 5,15 mm de ancho, derivación 50 Ω = 3,01 mm). Con las ramas a λg/4 teóricas (25,2 y 25,8 mm) resuena un 8 % alto (1710 MHz); **×1,08 (27,3 × 27,9 mm)** lo centra: a 1575 MHz S11 −28,6 dB, aislamiento −28,9 dB, S21 −3,49 y S31 −3,21 dB, desfase 90,0°, pérdida extra 0,33 dB (tanδ 0,02: suma ruido en RX), banda útil (S11 e S41 < −15 dB, desequilibrio < 1 dB, fase ±5°) 1470–1715 MHz. **Los puertos MSL deben empezar en el borde de la malla** (la PML): con 8 mm de sustrato más allá la línea refleja (S11 −0,5 dB incluso en una recta); validar con `simular(..., recta=True)`. **Sin balun ni cruce (28-11, `herramientas/placa_helice.py`, simulado)**: en vez de alimentar cada dipolo en el centro, se alimentan los cuatro pies con 0°/90°/180°/270° (la suma de corrientes es cero: la masa no hace de referencia). Cada pie recibe una microstrip de 3 mm desde el borde de la placa, con masa solo fuera de un hueco cuadrado de semilado 20 mm; sin las tiras radiales el brazo debe ser más largo que en el modelo de rendija central. Simetría de orden 4: una sola simulación (puerto 1) da todo (S circulante, modo de cuadratura Γ = Σ s_k e^(−jψk); el campo del puerto m es el del 1 girado 90°·m). D 32 mm, ¼ de vuelta, sentido −1: **k = 0,64–0,65 (altura 17–18 mm) resuena en 1575–1590 MHz con R ≈ 14–15 Ω** (como la red L de antes), RHCP con ψ = −90° y AR 0 dB en el cénit (por simetría). **Con puertos MSL en el borde de la malla la eficiencia salía 17–25 % y cambiaba con la caja de NF2FF: era un artefacto (las líneas cruzan la caja)**. Con **puertos concentrados dentro de la placa (`interno`, por defecto: puerto de 50 Ω entre la línea y la masa a `rg` + 5 mm, placa de semilado 30 mm, 48 mm de aire y la caja por defecto envolviéndolo todo)** el balance cierra: 101 % en aire sin pérdidas y **99–100 % con FR4** (el campo va por el aire). Resultado (k 0,64, D 32 mm, FR4 1,6 mm, sentido −1, ψ = −90° = RHCP): S11 −15 dB y 59 − j18 Ω en el puerto (sin red L: el trozo de línea entre pie y puerto ya transforma; con k 0,67 −12 dB), ganancia RHCP 3,9 dBi en el cénit y −0,2 dBi a 60° del cénit (30° de elevación), AR 0 dB en el cénit, LHCP −14 dB a 60°. Pendiente: sin red L hay que **repetir con el híbrido y la longitud real de las líneas**, las redes L y el híbrido en el marco de masa (la placa necesita unos 100 × 100 mm), el cableado a cuatro fases (híbrido + dos divisores de 180°) y medirla.
97. **RFID (02-12, `antenas/rfid.py`, estudio en `docs/desarrollo/rfid.md`)**: `bobina_nfc` (13,56 MHz, espiral cuadrada de Mohan, se calcula: `info['sin_simulacion']`, puerto con
    `conector.SIN` para que el exportador no ponga un SMA; el retorno por B.Cu va ancho (1,2 mm) o KiCad da `via_dangling`) y `etiqueta_uhf` (dipolo con meandros, `puerto` tipo `coaxial` en el
    hueco del chip: la Z de entrada sale de la FDTD y τ = 4 Rc Ra/|Zc+Za|² se calcula por circuito, sin puerto complejo). `vueltas_que_caben` recorta las vueltas si el lado no da (los
    tests de `comprobar_tipos` generan todo a 868 MHz). Q y capacidad parásita son estimaciones sin calibrar (`K_PROXIMIDAD`). **LF no cabe en una placa** (1,4 mH con 1 nF; una espiral de
    150 mm da 0,3 mH). Chip por defecto típico (11 Ω, 1,3 pF, −18 dBm): cambiarlo por la hoja de datos. `antena_siw` lleva el extra `factor_separacion` (réplica del artículo de
    Maged 2018 a 5 GHz: `herramientas/replica_siw_cubesat.py`, εr 10,2).
98. **Superdirectivas (04-12, sin simular; tres tipos en `planares.py`)**: `superdirectiva` (un parásito), `yagi_supergain` (`parasitos` 1–4 con `conicidad`; mismo generador, `generar_superdirectiva(clave=)`) y `huygens_planar`
    (`generar_huygens`: dipolo + bucle rectangular parásito delante, partido en el centro de su lado superior y cargado con `carga_X`; el haz sale hacia +y o −y según el signo: **hay que mirarlo al simular**). Carga por
    `_carga` (huella, corte y elemento concentrado) y `_anillo`. **Añadidos después (04-12, también sin simular)**: `huygens_planar` con `conexion` = 1 = «Egyptian axe dipole» (el bucle cuelga de las puntas de los dos brazos y
    **se cierra con un solape de `solape` mm entre las barras de F.Cu y B.Cu**: un condensador de placas paralelas, C ≈ ε0·εr·solape·ancho/h, sin componente); `bucles_superdirectivos` (bucle excitado antipodal cerrado
    con ese mismo solape + anillo parásito cargado delante; `estimar_f_bucles` = L del anillo equivalente con C del solape +50 % de borde, sin calibrar; con sustrato fino da `ValueError` si el bucle sale menor que 3 pistas:
    bajar el solape) y `array_superdirectivo` (dos dipolos alimentados con T de dos ramas de `z_rama` Ω; la rama 2 rodea el dipolo 1 por la izquierda y su largo da el retardo `desfase` (de ~180° + 360·d/λ), añadiendo
    vueltas de λg si el camino mínimo ya lo pasa; hd = altura de la línea sobre el dipolo 2). Los tres con DRC limpio en FR4 (868 y 2441,75 MHz), RO4350B y PTFE de ≤ 0,9 mm. **No se hicieron**: ESPAR con varactores (polarización DC),
    aperturas, metasuperficies ni nanoantenas de Kerker (no son PCB), ni el parche con bucle (modos TM + TE). `superdirectiva` = dipolo antipodal excitado + tira parásita en F.Cu a `separacion` mm delante (+y), de largo
    `factor_parasito` × `largo`, con una reactancia `carga_X` (Ω a la f de diseño; > 0 bobina, < 0 condensador, 0 = tira continua) en su centro: componente 0603/0402 (`ajuste._componente`) y elemento concentrado
    de la FDTD en `Antena.ajuste['condensadores']` (sin fiabilidad con C ≥ 2 pF o L < 1 nH, lección 77; los valores por defecto ya avisan). Sale con FR4, RO4350B y PTFE; DRC limpio en FR4 y en los PTFE de 0,65–0,9 mm
    (con ZYF265D de 1,65 mm da `clearance` en el SMA y la vía, pero **el dipolo y el Moxon dan lo mismo**: es de la línea de 50 Ω ancha, no del tipo). `herramientas/superdirectiva.py` (MoM de `hilos.py`, en el aire, solo
    cobre): par de dipolos de 58 mm (0,472 λ) a 2441,75 MHz con el segundo cargado con jX: **0,08–0,15 λ dan 6,5–6,8 dBi realizados (η 87–96 %)** frente a 2,15 del dipolo; por debajo de 0,1 λ la impedancia de
    entrada cae a 5–15 Ω con reactancia −16…−30 Ω (S11 −1…−5 dB: pide red en L) y a 0,15 λ adapta sin componente (−10,7 dB, 27,6 − j4,4 Ω, F/B 5,4 dB). Tolerancia: ±0,1 mm en la separación o ±0,2 mm en el largo mueven
    < 0,05 dB la ganancia; con la reactancia fija, ±1 % de frecuencia mantiene ±0,3 dB y el F/B es lo más sensible. Pendiente: barrido bayesiano en GPU (separación, factor, X, ancho) en FR4 y PTFE y calibrar `K_SUPERDIR`. **05-12**: `array_superdirectivo` con `elementos` 3–4 (`_generar_array_sd_n`: N−1 ramas que salen en serie del tronco y entran por debajo a cada dipolo; retardo k·`desfase` por la anchura del lazo; placa de ~100 × 55 mm con 3 y de ~110 × 70 con 4; con z_rama 150 la línea sale de 0,2 mm en FR4 de 1,6 mm y se dibuja a ese mínimo; DRC limpio; sin simular). **Dos columnas** (`columnas` = 2, 4 filas × 2 = 8 dipolos con `elementos` 4): T de dos líneas de 100 Ω desde el conector; `espejo` 0 = segunda columna trasladada (separación mínima ~110 mm por los lazos), `espejo` 1 = imagen especular con los lazos hacia fuera (separación ~λ0/2): su corriente va invertida (los brazos de F.Cu y B.Cu cambian de lado) y se compensa con λg/2 desplazando λg/4 el nodo de la T; DRC limpio a 868 y 2441,75 MHz, sin simular (si el haz sale mal, comprobar primero esa inversión). Con z_rama 150 las líneas salían de 0,2 mm y parecían desconectadas: por defecto 100. **Signo del retardo (05-12, método de momentos de `hilos.py`)**: para el haz hacia +y el dipolo de delante va retrasado ~180° − 360·d/λ (135° a 0,125 λ: 6,2 dBi, F/B 27 dB en el aire); la fórmula anterior (180° + …, 225°) lo manda hacia −y. Con N dipolos de igual amplitud el retardo por elemento óptimo baja (≈165° con 2, 110° con 3, 90–120° con 4). `info['haz_estimado']` da la dirección del máximo de dipolos ideales con el retardo elegido. **Dos usos**: haz en el plano (+y, tipo Yagi: desfase ~135°, separación ~0,125 λ) o perpendicular (+z, tipo panel: desfase ~0°, separación ~0,4–0,5 λ) con `reflector` = 1 opcional (lámina PEC a `separacion_reflector` λ0 por debajo, segunda placa al exportar; no sirve con el haz en el plano). Barridos: `SD3_array_N2/3/4` (+y) y `SD4_Z_N2/3/4` (+z con reflector). **Serigrafía (05-12)**: opción `haz` (por defecto activa) de `presentacion.lineas_serigrafia`: si `info['direccion_haz']` existe ('y+', 'y-' o 'z', hoy solo `array_superdirectivo`) rotula «HAZ: lado opuesto al conector», «lado del conector» o, en perpendicular, «cara F.Cu (reflector detrás)» / «perpendicular, 2 caras»; para que otro tipo la tenga, basta con poner `info['direccion_haz']` en su generador. Con la misma opción `exportar_todo(..., flecha=True)` dibuja en B.SilkS (`exportar._flecha`, 16 → 5,5 mm, se coloca antes que el logo y el texto) una flecha hacia +y/−y o, en perpendicular, un círculo con una cruz (sale por F.Cu: se aleja de quien mira la cara inferior) o, sin reflector, uno con cruz y otro con punto; la interfaz y la web ya lo pasan. Barridos FR4 del 05-12 (`salidas/_barridos/SD_*`): huygens_planar parásito −21,3 dB, superdirectiva −13,4 dB (D 5,5 dBi, haz hacia −y), yagi_supergain −12,6 dB, array de 2 −17,8 dB (haz casi perpendicular); el Egyptian axe y los bucles dieron R de 7 y 2 Ω y `barrido.py` los cortó con `--corte 3` (usar `--corte 0`).
    **Yagi supergain funcional (06-12, GPU)**: con la carga capacitiva el haz sale hacia +y (con X > 0, hacia −y: el parásito hace de reflector). `yagi_supergain` con 2 directores, largo 46,5, factor 0,897, conicidad 0,82, separación 16,9 mm y `carga_X` −65 Ω (≈ 1 pF) da −12,4 dB, banda 2365–2535 MHz, 5,7 dBi, η 89 %; con malla de 0,2 y 0,288 mm igual (−12,3/−12,1 dB), con 0,4 mm −9,0 dB y −2,5 % de f. `superdirectiva` con director continuo (X = 0): −11 a −12 dB pero 3,7–3,8 dBi. **El array de dos dipolos alimentados (`array_superdirectivo`) no funciona**: el haz va a −z o −y y D ≤ 4 dBi con cualquier desfase; el camino mínimo de la rama 2 ya da 468° (rodea los brazos del dipolo 1) y la fase real no sigue a `desfase`. Los barridos buscan por S11: mirar siempre la dirección del haz (SD5/SD6/SD7 en `salidas/_barridos`). **Cierre de la tanda (07-12, GPU)**: `superdirectiva` con X > 0 (largo 45,32, factor 0,8, separación 30, X +60) da el haz hacia −y (el parásito hace de reflector): −24,7 dB, 5,9 dBi, η 86 % con malla de 0,25 mm; con 0,2 mm la bobina concentrada hace divergir la FDTD (S11 +45 dB). `huygens_planar` con bucle parásito (conexión 0, largo 48,36, bucle 23,9 × 15,3, sep 20, X +150) da −16,9 dB, 4,4 dBi, η 91 %, haz +y; el «Egyptian axe» y `bucles_superdirectivos` no adaptan (R 2–9 Ω): marcados «no funciona». `yagi_supergain`: 3–4 directores suben solo 0,3–0,5 dB (6,0 dBi); 868 MHz −27 dB, 5,5–5,7 dBi; 5,8 GHz adapta pero el haz sale atrás. `array_superdirectivo` con reflector (haz perpendicular): **el FR4 era el límite**: con 4 dipolos da 10 dBi y η 61 % en FR4 y 11–12 dBi con η 96 % en PTFE ZYF265D de 1,52 mm (`barrido.py --sustrato`); defaults = punto B (largo 50,49, separación 68,61, desfase 37,93: −20,6 dB a 0,415 mm y −22,1/−13,3 dB a 0,33/0,5 mm). **El punto A (−27 dB a 0,415 mm) era un punto afortunado de la malla** (−9/−10 dB con 0,33 y 0,5 mm): verificar siempre un óptimo con 2–3 pasos (lección 70). Con 2 columnas el S11 no baja de −8 dB; en el plano sin reflector no funciona. **Trampa**: la caché de `%TEMP%\antenas_sim` llegó a 28 GB y llenó C: a mitad de un barrido (`HDF5 … Address overflowed`, `FileNotFoundError: port_it_1`); vaciarla por subcarpetas (`Remove-Item` sobre la carpeta entera lo bloquea la herramienta). Bigotes: defaults = VBIG5 (5 bigotes, largo 22,51, abanico 22,6°, curvatura 77,5°, exterior 0,878, pista 2,3 mm; el ancho de pista va en `_P_LINEA`, no se ha cambiado). Literatura (resúmenes, sin leer los artículos): Fusco y Asimonis (dos dipolos alimentados a 0,2 λ, 6,3 dBi realizados a 3,5 GHz), Hammoud et al. (monopolos plegados con parásitos cargados, 8 dBi medidos, η 47 %).
96. **Optimizar la J-pole de Koch y la recta (28–29-11, `herramientas/optimizar_jpole_koch.py`)**: (a) **el óptimo cambia con la iteración** (sobre todo la toma: 0,38 en la it. 2, 0,135 en la 3, 0,54 en la 1): optimizar cada iteración por separado (`--iteracion N`, `--tipo jpole`) con su propio tamaño de partida; (b) **si el mejor punto toca un borde del rango, ampliarlo y repetir** (`--refino 1|2`, tablas `REFINO`/`REFINO2`): la it. 1 pasó de −8 a −19,6 dB al subir el tope de la toma, la 3 de −14 a −18,7 al bajarlo; una pasada extra en sentido contrario no mejoró (−15,7); (c) objetivo `MIXTO` (centro + peor borde de la ISM) con tres casos (mallas 0,4/0,55 y cable de 8 cm); **verificar luego el mejor con cuatro mallas (0,3–0,7 mm) y cable**: la recta y la it. 1 resuenan 100 MHz bajas con 0,7 mm (−5/−6 dB), la 2 y la 3 no. Las diferencias de −19 a −21 dB entre diseños no deciden nada: elegir por robustez y tamaño. (d) Un encadenado de pasadas con `Start-Process -Command "…"` murió por las comillas sin avisar: usar un `.ps1` con `-File` y mirar el log. Resultados en `docs/desarrollo/placas_pedidas_2G4.md`; todo simulado, sin medir.

99. **Parches con sonda y modo bayesiano (09/10-12, `antenas/parches_directos.py`, estudio en `docs/desarrollo/rflab_estudio.md`)**: 13 tipos nuevos inspirados en RFLab (sonda, disco, CP truncado, casi cuadrado, U, E, gap, triangular, λ/4 con vías, ranura anular, ILA, MIFA, bibanda). **La resistencia de borde de libro (321 Ω, Balanis) no vale en FR4**: las pérdidas la bajan a ~105 Ω en paralelo y la sonda simulada adapta a 7 mm del borde, no a 10,7 (`r_con_perdidas`: R_pérdidas = 156 Ω × 0,02/tanδ); con PTFE sí valdría. La muesca del rectangular sigue la misma regla (la más corta, 8 mm, es la mejor) y no se toca la 199 Ω de `_parche_rectangular_dims`. **Las K de frecuencia** (f simulada/f de la fórmula) salen 0,92–0,96 en parches con sonda. **Polarización circular**: el CP truncado da AR 2,7 dB con corte 0,114·a pero es muy sensible (0,09 → 7,2 dB, 0,14 → 4,5); el casi cuadrado necesita asimetría ≈ 0,025 (con 0,013 da AR 7,8 dB). `barrido.py --modo bayes` con `--ar-max`/`--eta-min` encontró en 16–24 simulaciones lo que las rejillas no (parche en E de η 3 % a 54 %, ILA de −6,7 a −17 dB, casi cuadrado circular). No arregló U, ranura anular ni λ/4 con vías. Todo en FR4 a 2,4 GHz y sin medir; los valores optimizados están en `tipos.DISENOS_SIMULADOS`.
100. **Revisión del estado real (22-12)**: (a) **«adapta» no dice nada sin la ventana**: `peor_banda_dB` es el máximo en la ventana `--bw` del barrido, y varios parches se dieron por buenos con 20 MHz cuando la ISM son 83,5. Un tipo es
    «Validada» solo si cubre la banda entera; si no, «Banda incompleta». (b) **Publicar la ganancia, no la directividad** (`radiacion.ganancia_dBi`): en parches de FR4 hay ~3 dB entre una y otra; en la 0.7.0 se publicó la directividad.
    (c) **PTFE**: sube la η de los parches de ~50 a ~90 % pero no ensancha la banda (ninguno suelto cubre la ISM con 1,52 mm); en dipolos e IFA aporta < 1 dB; compensa en arrays. Resultados en
    `docs/desarrollo/campana_18-22-12.md`. (d) **Con PTFE ≥ 1,5 mm la línea de 50 Ω (4,15 mm) pisa los pads de masa del SMA**: `exportar._estrechar_en_sma` la deja en 3,9 mm en los ~5 mm del conector (no está en la simulación). Un diseño
    nuevo en otro sustrato no está terminado hasta pasar el DRC en ese sustrato. (e) `tipos.DISENOS_SIMULADOS`: la clave admite un tercer elemento con las opciones (directores, iteración, alimentación…) que fijan la variante simulada; sin él, el diseño
    se aplicaría a variantes que no se han simulado. (f) **Medido frente a simulado** (seis antenas, 2,4 GHz): las que radian por el aire salen +1 a +6 % y el parche −0,8 %; cada puente del Koch baja un 2–3 %, no el 6,3 % calculado. (g) Antes de escribir
    «está en cola» o «nada se ha medido», mirar la cola y `vna/medidas/`: las dos cosas se escribieron siendo falsas.
101. **Antena desde los Gerber (23-12)**: (a) la fórmula de la MIFA se queda en la mitad del brazo fuera de 2,4 GHz (a 868 MHz resonaba en 1387): `integrar._radiador` escala el diseño simulado de 2,4 GHz. El mismo brazo de 102 mm da 875 MHz (−10,3 dB) en 80 × 110 mm y 1090 en 40 × 60: la frecuencia depende del tamaño de la placa, no solo del brazo. **Un monopolo no puede ir en una ranura de la masa**: con 3 mm de margen a cada lado η 9 % y −0,5 dB; con λ0/8 (`_colocar`), η 96 %. Aun así no son fiables: el recto resuena a 2,4 GHz con 18,5 mm en una esquina y 22,2 en el centro del borde, y en placas de 85–100 mm ninguno pasa de −8,4 dB (la IFA sí: −12,2 a −17 en cuatro placas): la interfaz lo avisa. **Al validar en placas ajenas, probar varios tamaños**, y borrar el `resultado.json` anterior (una simulación fallida por disco lleno dio por bueno uno viejo). (b) Al buscar la
    resonancia en una placa ajena, rango ancho (0,5–1,7) y no rendirse si cae en el borde. (c) En la masa simulada, las pistas ajenas dejan **ranura**; si se funden con la masa, comparar con la masa entera siempre da «0 %».
    (d) Paso 0,3 mm: una pista corriente abre una ranura de ~0,6 mm y con menos de 2 celdas se cierra. (e) `i18n` guarda los catálogos en memoria: tras traducir hay que reiniciar el servidor de la interfaz.
102. **La interfaz no usa orjson (29-12)**: hasta la 3.13.0 tiene avisos sin versión corregida. `gui/sin_orjson.py` lo bloquea (se importa antes que `nicegui`) y limpia NaN, infinitos y tipos de numpy, que el `json` de respaldo de NiceGUI no admite. Quitarlo y subir orjson en el lock cuando haya corrección. Chirptenna Wire usa NiceGUI y sigue con orjson.
