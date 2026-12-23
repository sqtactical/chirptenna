# Chirptenna · estado y siguientes pasos (23-12-2026)

Nota de traspaso entre sesiones: qué hay hecho, qué falta y en qué orden. Lo estable (estructura, cómo se ejecuta, reglas y lecciones aprendidas) está en
[`CLAUDE.md`](CLAUDE.md); el plan por fases, en [`ROADMAP.md`](ROADMAP.md); lo publicado en cada versión, en [`CHANGELOG.md`](CHANGELOG.md); el estado de cada tipo, en
[`docs/ESTADO_REAL.md`](docs/ESTADO_REAL.md) (generado). Las notas antiguas están en [`docs/desarrollo/historial.md`](docs/desarrollo/historial.md).

## Estado

- **Versión publicada: v0.8.0-alpha** (23-12, pedida por el usuario): antena desde los Gerber y la revisión del 22-12. Sustituye a la 0.7.1, que no salió.
- **README rehechos (23-12)**, castellano e inglés: portada con capturas de la web y del PC, gráfica del S11 medido y tablas largas plegadas.
- **Simulaciones paradas por el usuario (22-12)**. En la cola queda `RF62b` y hay 14 trabajos en `%LOCALAPPDATA%\antenas\cola\aparcados` (array de parches y panel en PTFE). No relanzar sin que lo pida.
- **Medido (22 y 28-11, 2,4 GHz, FR4, solo S11, una unidad de cada placa)**: seis antenas. Cubren la ISM el Sierpinski (+1,0 %), el dipolo con coaxial (+3,2 %) y el Koch con los puentes abiertos
  (~+6 % en el borde bajo); solo en parte la Yagi (+3,6 %, −8 dB) y el parche (−0,8 %, 21 MHz); la J-pole de Koch no adapta. La tabla, en
  [`placas_pedidas_2G4.md`](docs/desarrollo/placas_pedidas_2G4.md). No hay medidas de ganancia ni eficiencia, ni ninguna placa de 868 MHz, 5,8 GHz o PTFE.
- **εr del FR4 sin cerrar**: 4,2–4,55 contra la simulación 3D, 4,9–5,0 con fórmulas; el programa usa 4,5. El S30 del cupón B sale un +6…9 % sin explicar (sospecha: el SMA). El cupón C sigue
  **en standby** por decisión del usuario.
- **Catálogo: 66 tipos** (3 medidos, 21 validados en simulación, 13 con la banda incompleta, 17 pendientes y 12 que no funcionan). El 22-12 se revisaron todos contra los datos y se crearon los estados
  «Medida» y «Banda incompleta».
- **Campaña del 13 al 22-12** ([`campana_18-22-12.md`](docs/desarrollo/campana_18-22-12.md)): el PTFE sube la η de los parches de ~50 a ~90 % y la ganancia de ~3 a ~7 dBi, pero no ensancha la banda; en arrays sí
  compensa. Siete diseños en PTFE han pasado al programa (`tipos.DISENOS_SIMULADOS`).
- **Exportación corregida (22-12)**: con PTFE ≥ 1,5 mm la línea de 50 Ω pisaba los pads de masa del SMA; ahora se estrecha junto al conector. El UWB coplanar no baja de 0,2 mm de hueco.
- **Antena desde los Gerber (23-12, experimental)**: página «Ponerla en mi placa» en la web (sin simulación) y en el escritorio (con simulación y asistente de problemas). Las
  seis placas de `placas/` se leen y ninguna tiene sitio libre: el programa lo dice y no exporta. Solo ha salido entera con la placa sintética. **Falta**: una placa real con hueco, fabricarla y medirla. En simulación, la IFA cubre la banda en las cinco placas probadas (cuatro a 2,4 GHz y una a 868 MHz) y la MIFA a 868 MHz va justa; los monopolos fallan en placas de 85 mm o más (avisado en la interfaz). La MIFA a 2,4 GHz no se ha simulado en una placa ajena.
- **Integración (fase 3)**: hecha casi toda en parte; falta probarla con una placa real del usuario y en KiCad con interfaz.
- **Chirptenna Wire** y **Chirptenna VNA** son repositorios aparte; no se desarrollan aquí.

## Siguientes pasos

1. **Dependencias**: orjson 3.13.0 (un aviso crítico) y pillow 13.0.0 seguían sin versión corregida el 23-12: mirarlo antes de la próxima release.
2. **Medir mejor lo que ya hay** (con el usuario delante; es lo que más aporta): segunda unidad de cada placa, y la Yagi y la J-pole de Koch con ferrita y otro cable. Separa el diseño de la soldadura y del cable.
3. **Segundo pedido** (ROADMAP, fase 2): 868 MHz (monopolo o Koch, IFA, dipolo), LPDA o bigotes, la J-pole de Koch optimizada (it. 2 o 3; cotas en `placas_pedidas_2G4.md`) y, si se quiere validar el PTFE, el array
   superdirectivo o el parche con parásito.
4. **Verificar con otra malla** lo que solo tiene una (lista en `campana_18-22-12.md`) antes de añadir más barridos.
5. **Llevar a los valores por defecto** lo optimizado que aún no lo está: J-pole de Koch, antena de ranura (−24,7 dB) y Moxon (−16,9 dB con tres mallas).
6. **Simulador**: puerto coplanar (`uwb_cpw`), dos puertos (`yagi_cruz`) y el conector SMA, que no está modelado y es sospechoso en los cupones.
7. **Sin arreglo a la vista**: `yagi_bibanda` (la banda baja no adapta), `monopolo_bibanda` en 5–6 GHz (−3 dB) y las dos bandas en J-pole e IFA (dependen de la malla).

## Cómo ejecutar

```
%LOCALAPPDATA%\antenas\venv\Scripts\python.exe gui/app.py                    # interfaz en http://localhost:8080
%LOCALAPPDATA%\antenas\venv\Scripts\python.exe herramientas/comprobar_tipos.py   # antes de cada release
```

Instalar o recrear el entorno: `instalar.bat` (guía en [`INSTALAR.md`](INSTALAR.md)). Para una release:
1. Subir `antenas.__version__`.
2. Añadir una sección al CHANGELOG.
3. Pasar `comprobar_tipos.py` (en 4 partes a la vez con `--parte i/4`, cada una con su carpeta) y repetirlo con `--sustrato "PTFE ZYF265D 1,52 mm"`.
4. `gh release create vX.Y.Z-alpha --prerelease`.
5. `gh workflow run web.yml --ref main`: el flujo que lanza la release falla siempre («Tag … is not allowed to deploy to
   github-pages»: el entorno solo acepta `main`), así que la web se publica a mano. Si la CI falla al descargar KiCad
   (504 de GitHub), relanzar con `gh run rerun <id> --failed`.
