<p align="center">
<picture>
<source media="(prefers-color-scheme: dark)" srcset="docs/logo/chirptenna_texto_oscuro.png">
<img src="docs/logo/chirptenna_texto.png" alt="Chirptenna" width="560">
</picture>
</p>

<h1 align="center">Design printed antennas for your PCB</h1>

<p align="center">Pick an antenna, size it for your frequency and take it to KiCad.<br>In the browser with nothing to install, or on your PC with openEMS simulation and NanoVNA measurements.</p>

<p align="center">
<a href="https://sqtactical.github.io/chirptenna/?idioma=en"><img src="https://img.shields.io/badge/%F0%9F%8C%90_Try_it-in_your_browser-1565c0?style=for-the-badge" alt="Try it in your browser"></a>
<a href="https://github.com/sqtactical/chirptenna/releases"><img src="https://img.shields.io/badge/%F0%9F%92%BB_Download-for_Windows-c8892b?style=for-the-badge" alt="Download for Windows"></a>
<a href="MANUAL.en.md"><img src="https://img.shields.io/badge/%F0%9F%93%96_User-manual-2f6b3a?style=for-the-badge" alt="User manual"></a>
</p>

<p align="center">
<a href="https://github.com/sqtactical/chirptenna/actions/workflows/comprobar.yml"><img src="https://github.com/sqtactical/chirptenna/actions/workflows/comprobar.yml/badge.svg" alt="Automated checks"></a>
<a href="https://github.com/sqtactical/chirptenna/releases"><img src="https://img.shields.io/github/v/release/sqtactical/chirptenna?include_prereleases&label=version" alt="Latest version"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/licence-AGPL--3.0-blue" alt="AGPL-3.0"></a>
</p>

<p align="center"><a href="README.md">Castellano</a> · <b>English</b></p>

<p align="center"><a href="docs/capturas/portada/en/pc_diseno.png"><img src="docs/capturas/portada/en/pc_diseno.png" alt="Designing a 2.4 GHz Sierpinski monopole in the desktop program" width="820"></a></p>

**Chirptenna** (from *chirp*, LoRa's modulation, and *antenna*) generates PCB-printed antennas: fractal, directional and reference designs.
It is aimed at Meshtastic LoRa nodes (868 MHz) and at 2.4 GHz.

> [!WARNING]
> **Alpha version.** Almost everything is validated in simulation only. Of six 2.4 GHz antennas built and measured, three cover the whole band, two
> only part of it and one does not match: [see the measurements](#what-has-been-measured). Always measure your board before trusting it.

## Web or PC: pick how to use it

<table>
<tr>
<td width="50%" valign="top"><a href="docs/capturas/portada/en/web_galeria.png"><img src="docs/capturas/portada/en/web_galeria.png" alt="🌐 In the browser" width="100%"></a><br><b>🌐 In the browser</b><br>Design and download for KiCad. Everything runs in your browser: nothing is sent to any server.<br><a href="https://sqtactical.github.io/chirptenna/?idioma=en">Open the web version</a></td>
<td width="50%" valign="top"><a href="docs/capturas/portada/en/pc_simulacion.png"><img src="docs/capturas/portada/en/pc_simulacion.png" alt="💻 On your PC" width="100%"></a><br><b>💻 On your PC</b><br>It also simulates, tunes the size to the frequency, produces the Gerbers and measures the board.<br><a href="https://github.com/sqtactical/chirptenna/releases">Download</a> · <a href="INSTALL.en.md">How to install it</a></td>
</tr>
</table>

| | 🌐 Web | 💻 PC (Windows) |
|---|:---:|:---:|
| Every antenna type, sized for your band | ✅ | ✅ |
| KiCad board and footprint, DXF | ✅ | ✅ |
| Putting the antenna on your board's Gerbers (experimental) | ✅ | ✅ |
| Spanish, English, French and German | ✅ | ✅ |
| Simulating with openEMS and tuning the size | — | ✅ |
| Gerbers and drill files for JLC, with KiCad's DRC | — | ✅ |
| 3D enclosure and PDF report | — | ✅ |
| Measuring with a NanoVNA-H and tuning the board | — | ✅ |
| Installation | None | `instalar.bat` |

## How it works

| 1 · Choose | 2 · Design | 3 · Simulate 💻 | 4 · Manufacture | 5 · Measure 💻 |
|---|---|---|---|---|
| Antenna type, band and substrate | The program works out the size and checks JLC's rules | openEMS gives S11, Smith chart, pattern and gain, and corrects the size | KiCad, DXF and Gerber, with your silkscreen | The assistant calibrates the NanoVNA and says what to cut or solder |

<table>
<tr>
<td width="50%" valign="top"><a href="docs/capturas/portada/en/pc_galeria.png"><img src="docs/capturas/portada/en/pc_galeria.png" alt="Choose antenna" width="100%"></a><br><b>Choose antenna</b><br>Types grouped by use, with a drawing and their real status.</td>
<td width="50%" valign="top"><a href="docs/capturas/placa_yagi.png"><img src="docs/capturas/placa_yagi.png" alt="Get the board" width="100%"></a><br><b>Get the board</b><br>An exported Yagi, both sides rendered in KiCad, with its silkscreen.</td>
</tr>
</table>

## Put it on your own board

<p align="center"><a href="docs/capturas/portada/en/integrar.png"><img src="docs/capturas/portada/en/integrar.png" alt="Inverted-F antenna placed on a board from its Gerbers" width="820"></a></p>
Is your board already designed? Upload the Gerber .zip and mark the RF pin. Chirptenna:

- places the antenna and clears its area;
- draws the 50 Ω line;
- warns about what may cause problems;
- gives you the Gerbers back.

On the PC it also simulates the antenna on your board.

**Experimental**: no board made this way has been manufactured yet.

**[Try it on the web](https://sqtactical.github.io/chirptenna/integrar.html?idioma=en)**

## What has been measured

S11 measured with a NanoVNA-H, one board of each type (JLCPCB, 1.6 mm FR4). The antenna matches where the curve drops below the −10 dB line.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="docs/capturas/medidas_en_oscuro.png">
<img src="docs/capturas/medidas_en_claro.png" alt="Measured S11 of six 2.4 GHz antennas: Sierpinski, dipole and Koch cover the band; Yagi and patch only partly; the Koch J-pole does not match">
</picture>

**Only S11 has been measured**: every gain, efficiency and radiation pattern in this project comes from simulation.

<details>
<summary><b>Measured against simulated, in numbers</b></summary>

| Antenna (2.4 GHz) | Simulated minimum | Measured minimum | Offset | Worst S11 in 2400–2483.5 MHz | Covers the band (≤ −10 dB)? |
|---|---|---|---|---|---|
| Sierpinski monopole | 2476 MHz | 2502 MHz, −34 dB | +1.0 % | −20 dB | Yes |
| Straight dipole with coax | 2464 MHz | 2542 MHz, −33 dB | +3.2 % | −14 dB | Yes |
| Koch monopole with tuning bridges | band 2181–2484 MHz | band 2317–≥ 2700 MHz | ~+6 % (lower edge) | −11 dB | Yes |
| Straight Yagi, 2 directors | 2447 MHz | 2534 MHz, −12 dB | +3.6 % | −8 dB | No: 2481–2582 MHz |
| Rectangular patch | 2438 MHz | 2419 MHz, −12 dB | −0.8 % | −4 dB | No: 2408–2430 MHz |
| Koch J-pole | 2460 MHz | does not match | — | −0.3 dB | No |

Nothing has been built at 868 MHz, at 5.8 GHz or on PTFE. The εr of the FR4 is still not settled: the coupons give 4.2–4.55 against the 3D
simulation and 4.9–5.0 with formulas; the program uses 4.5. Details (in Spanish) in
[`docs/desarrollo/placas_pedidas_2G4.md`](docs/desarrollo/placas_pedidas_2G4.md), and the summary of what is real and what is not in
[`docs/ESTADO_REAL.md`](docs/ESTADO_REAL.md).

</details>

**Real measurements wanted.** If you build an antenna and measure it, share it with the
[“Real measurement”](../../issues/new/choose) template.

## Antenna types

There are 66 types, each with its status: 3 measured and 21 validated in simulation; the rest are partial, pending or do not work. Some of them:

<table>
<tr>
<td align="center" width="25%"><img src="antenas/miniaturas/monopolo_sierpinski.svg" alt="" width="120" height="90"><br>📏 Sierpinski</td>
<td align="center" width="25%"><img src="antenas/miniaturas/monopolo_koch.svg" alt="" width="120" height="90"><br>📏 Koch</td>
<td align="center" width="25%"><img src="antenas/miniaturas/dipolo.svg" alt="" width="120" height="90"><br>📏 Dipole</td>
<td align="center" width="25%"><img src="antenas/miniaturas/yagi_boom.svg" alt="" width="120" height="90"><br>⚠️ Yagi</td>
</tr>
<tr>
<td align="center" width="25%"><img src="antenas/miniaturas/ifa.svg" alt="" width="120" height="90"><br>✅ Inverted-F</td>
<td align="center" width="25%"><img src="antenas/miniaturas/mifa.svg" alt="" width="120" height="90"><br>✅ Meander inverted-F</td>
<td align="center" width="25%"><img src="antenas/miniaturas/dipolo_bowtie.svg" alt="" width="120" height="90"><br>✅ Bowtie</td>
<td align="center" width="25%"><img src="antenas/miniaturas/panel_dipolos.svg" alt="" width="120" height="90"><br>✅ Panel</td>
</tr>
<tr>
<td align="center" width="25%"><img src="antenas/miniaturas/vivaldi.svg" alt="" width="120" height="90"><br>✅ Vivaldi</td>
<td align="center" width="25%"><img src="antenas/miniaturas/lpda.svg" alt="" width="120" height="90"><br>✅ Log-periodic</td>
<td align="center" width="25%"><img src="antenas/miniaturas/parche_rectangular.svg" alt="" width="120" height="90"><br>⚠️ Patch</td>
<td align="center" width="25%"><img src="antenas/miniaturas/espiral.svg" alt="" width="120" height="90"><br>🧪 Spiral</td>
</tr>
</table>

📏 Measured · ✅ Validated in simulation · ⚠️ Partial band · 🧪 Pending · ❌ Does not work

<details>
<summary><b>See every type and its status</b></summary>

The figures are those of the best design of each type. “Validated in simulation” means that openEMS shows it matched (S11 ≤ −10 dB) over
the whole band and radiating, not that it has been measured. Gains include losses.

<!-- tipos:inicio (lo escribe herramientas/estado_real.py) -->

📏 Measured · ✅ Validated in simulation · ⚠️ Incomplete band · 🧪 Pending validation · ❌ Does not work

### Portable or omnidirectional node

| | Type | Status |
|---|---|---|
| 📏 | Koch monopole | Made and measured at 2.4 GHz (28 Nov): S11 ≤ −11 dB over the whole ISM band; it resonates somewhat higher than in simulation. Simulated from 868 MHz to 5.8 GHz |
| 📏 | Sierpinski monopole | Made and measured at 2.4 GHz (22 Nov): 2502 MHz, +1.0 % over simulation, and S11 ≤ −20 dB over the whole ISM band. Simulated from 868 MHz to 5.8 GHz |
| ✅ | Straight monopole (reference) | Validated in simulation (868 MHz to 5.8 GHz) |
| ✅ | Meander monopole (compact reference) | Validated in simulation (868 MHz to 5.8 GHz) |
| ✅ | Inverted-F antenna (F-shaped J-pole) | Validated in simulation (from 868 MHz to 5.8 GHz on FR4; on PTFE at 2.4 GHz, −19 dB) |
| ✅ | PIFA antenna (planar inverted-F) | Validated in simulation (868 MHz, 1.2, 2.4 and 5.8 GHz on FR4; on PTFE at 2.4 GHz, −17 dB) |
| ✅ | Inverted-L antenna (ILA) | Validated in simulation at 2.4 GHz on FR4: −17.2 dB, band 2295–2678 MHz, 2.4 dBi, η 94 %. On PTFE it stays at −7.4 dB |
| ✅ | Meandered inverted-F antenna (MIFA) | Validated in simulation at 2.4 GHz on FR4: −15.3 dB, band 2272–2741 MHz, 2.5 dBi, η 89 %. On PTFE it does not match (−3 dB) |
| ⚠️ | Two-strip monopole (dual band) | Simulated: the 2.4 GHz band works (FR4, −10 to −13 dB with four meshes), but the 5–6 GHz one does not (−3 dB): it is not dual-band yet |

### Fixed link or directional

| | Type | Status |
|---|---|---|
| ✅ | 2×2 / 4×4 dipole panel over a reflector (directional) | Validated in simulation (2×2 with dipoles or Sierpinski, 2.4 GHz) |
| ✅ | Antipodal Vivaldi | Validated in simulation (2.4 GHz in two profiles, wideband and high gain; 5.8 GHz) |
| ✅ | Log-periodic dipole array | Validated in simulation at 2.4 GHz: FR4 −16.6 dB, 6.9 dBi, η 84 %; PTFE −17 to −27 dB with three meshes, 7.0–7.5 dBi |
| ⚠️ | Rectangular patch (reference) | Made and measured at 2.4 GHz (28 Nov): 2419 MHz, −0.8 % from simulation, but with a 21 MHz band it does not cover the ISM band. At 5.8 GHz with a notch it does match (simulated only) |
| ⚠️ | Double-sided printed Yagi with boom (directional) | Made and measured at 2.4 GHz (22 Nov, straight): 2534 MHz, +3.6 % over simulation, and −8 dB in the lower part of the ISM band. In simulation it matches at 868 MHz, 2.4 and 5.8 GHz (on PTFE, −19 dB and 5.8 dBi) |
| ⚠️ | Rectangular patch with probe | Simulated at 2.4 GHz on FR4: matches from 2422 to 2487 MHz (−17.6 dB, 3.5 dBi, η 52 %), without covering the whole ISM band; on PTFE it does not match |
| ⚠️ | Circular patch (TM11 mode) | Simulated at 2.4 GHz on FR4: matches from 2401 to 2465 MHz (−20.5 dB, 2.9 dBi, η 49 %), without covering the whole ISM band; on PTFE it does not match |
| ⚠️ | E-patch (probe) | Simulated at 2.4 GHz on FR4: matches from 2421 to 2482 MHz (−19 dB, 3.8 dBi, η 54 %), without covering the whole ISM band; on PTFE, −7.5 dB at the worst point, 7 dBi and η 94 % |
| ⚠️ | Patch with a parasitic coupled at the edge (probe or notch) | Simulated at 2.4 GHz: on 1.52 mm PTFE it matches over 40–70 MHz depending on the mesh (7.7 dBi, η 93 %, beam at 15°), without covering the whole ISM band; on FR4 η 37 % |
| ⚠️ | Equilateral triangular patch (probe) | Simulated at 2.4 GHz on FR4: matches from 2393 to 2456 MHz (−15.0 dB, 2.5 dBi, η 47 %), without covering the whole ISM band; on PTFE it does not match |
| 🧪 | Moxon (directive rectangle) | Simulated at 2.4 GHz: −3.6 dB with the default values; optimized by hand −16.9 dB, 5.6 dBi, F/B 19 dB with three meshes. The default values are not the optimized ones yet. On PTFE it does not match (−4.3 dB) |
| 🧪 | Series-fed patch array | Simulated at 2.4 GHz: on FR4 it matches (−15.8 dB) but with η 32 %; on 1.65 mm PTFE, a borderline −10.5 dB, 9.8 dBi and η 90 %, with the beam at 24° and a single mesh |
| ❌ | Slots in SIW waveguide | Simulated at 2.4 GHz: on FR4 it matches but with η 12 %; on PTFE η 78 % and 7.7 dBi, but it does not match (−2.1 dB) |
| ❌ | Patch with a U-slot (probe) | Does not match in simulation: −5.6 dB on 1.6 mm FR4 and −4.8 dB on PTFE (η 92 %, 6.5 dBi) |
| ❌ | λ/4 patch with vias (half the area) | Simulated at 2.4 GHz: on FR4 it matches over ~40 MHz but hardly radiates (η 32 %, −0.4 dBi); on PTFE η 90 % but it does not match (−2.7 dB) |

### No ground plane

| | Type | Status |
|---|---|---|
| 📏 | Printed dipole (straight or Koch) | Made and measured at 2.4 GHz (28 Nov, straight with coax): 2542 MHz, +3.2 % over simulation, and S11 ≤ −13 dB over the whole ISM band. Simulated from 868 MHz to 5.8 GHz |
| ✅ | Sleeve dipole | Validated in simulation (868 MHz to 5.8 GHz) |
| ✅ | Bowtie dipole (bow tie) | Validated in simulation (bowtie and Sierpinski bowtie; 868 MHz to 5.8 GHz) |
| ✅ | Series dipole collinear (microstrip line) | Validated in simulation (2.4 GHz) |
| ✅ | Printed J-pole | Validated in simulation (from 868 MHz to 2.4 GHz; borderline at 2.4 GHz: from −6 to −12 dB depending on the mesh). No ground: the cable matters |
| ✅ | Folded dipole | Validated in simulation at 2.4 GHz on FR4 (−14 dB, 2.0 dBi, η 89 %); on PTFE it stays at −9.2 dB at 2.4 GHz and matches at 868 MHz (−12 dB) |
| ✅ | Whisker dipole (fan) | Validated in simulation with several meshes at 2.4 GHz (FR4, −17 to −27 dB; PTFE, −20 to −25 dB); on PTFE, also at 868 MHz and 5.8 GHz |
| 🧪 | Koch J-pole (fractal) | The 2.4 GHz board, made and measured (28 Nov), does not match (−0.3 to −1.5 dB). There are optimized designs, only simulated. At 868 MHz and 1.2 GHz it matches in simulation |

### Receive only (RX)

| | Type | Status |
|---|---|---|
| ✅ | Nearly square patch (circular, probe on the diagonal) | Validated in simulation at 2.4 GHz on FR4, with a single mesh: band 2380–2538 MHz, left-hand circular with an axial ratio of 3.3 dB, 3.1 dBi, η 50 %. On PTFE it does not match (−6.4 dB) |
| ⚠️ | Wideband planar monopole (UWB) | Simulated: −18 dB, 3.2 dBi, η 97 % at 2.4 GHz; in wideband it stays at −8.6 dB between 5 and 8 GHz |
| ⚠️ | Circularly polarized patch (truncated corners, probe) | Simulated at 2.4 GHz on FR4: matches from 2421 to 2533 MHz (−13.0 dB, 3.4 dBi, η 52 %), right-hand circular with an axial ratio of 2.7 dB; the cut is critical. On PTFE it does not match |
| 🧪 | Quadrifilar helix on flex (GPS) | Geometry, 3D view and flex strip only: not simulated from the interface |
| 🧪 | Archimedean spiral | Simulated at 2.4 GHz (24-11): 27.7 mm radius, axial ratio 0.9 dB, η 86 %; it matches with a 3.5 nH series coil (−19.8 dB by circuit, not checked in the FDTD or measured) |
| 🧪 | Turnstile (crossed dipoles) | Simulated at 2.4 GHz: matches (FR4 −17 dB; PTFE −16 to −24 dB with three meshes), but the axial ratio is 9–13 dB: no circular polarization |
| 🧪 | UWB monopole with coplanar line (CPW) | Just added, not simulated or validated: the simulator lacks a coplanar port |
| ❌ | Circular patch (dual feed) | Does not match: −1.2 dB at 2.4 GHz (η 7.5 %); centred on GNSS L1 (24 Nov) −5.4 dB, Z ≈ 20 Ω, η 26 % and axial ratio 10 dB. The two-edge feed needs reworking |

### Superdirective

| | Type | Status |
|---|---|---|
| ✅ | Two-strip superdirective antenna | Validated in simulation at 2.4 GHz: on FR4 −13.6 dB, 5.3 dBi and beam towards −y; on PTFE −10 to −18 dB depending on the mesh, 4.5 dBi and beam towards +y |
| ✅ | Supergain Yagi (closely spaced directors) | Validated in simulation: −12.5 dB, 5.3 dBi, η 90 % at 2.4 GHz; −24 dB, 5.2 dBi at 868 MHz. At 5.8 GHz the beam points backwards |
| ✅ | Planar Huygens source (dipole + loop) | Validated in simulation at 2.4 GHz with the parasitic loop: FR4 −12 dB, 4.0 dBi, η 91 %; PTFE −12 to −18 dB, 3.4 dBi. The connected loop does not work |
| ✅ | Superdirective array of two driven dipoles | Validated in simulation at 2.4 GHz only with a reflector and 4 dipoles on 1.52 mm PTFE: −11 dB, 11.7 dBi, η 97 %. On FR4, 8 dBi and η 61 %; without a reflector it does not work |
| ❌ | Superdirective loop pair | Simulated (06-12): input resistance of 2–9 Ω, does not match |

### RFID and NFC

| | Type | Status |
|---|---|---|
| 🧪 | RFID coil for 13.56 MHz (NFC / HF) | Calculated with Mohan's formula (02-12), not simulated or measured; Q and parasitic capacitance are indicative |
| 🧪 | UHF RFID tag (868/915 MHz) | Just added (02-12): geometry and figure of merit, not simulated or measured |

### Experimental

| | Type | Status |
|---|---|---|
| ✅ | Sierpinski arrowhead monopole | Validated in simulation at 2.4 GHz with iteration 1 (iterations 2 and 3 do not match) |
| ⚠️ | Minkowski patch | Simulated at 2.4 GHz: matches over ~40 MHz with η ~33 % on FR4; on PTFE η 89 % but it does not match (−3.4 dB) |
| ⚠️ | Patch with coupled parasitic (flat alternative to stacked) | Simulated at 2.4 GHz: on PTFE it matches from 2425 to 2465 MHz (7.3 dBi, η 91 %), without covering the ISM band; on FR4 it does not match (−2.8 dB) |
| ⚠️ | Franklin collinear (hairpins) | Simulated at 2.4 GHz: matches over 62 MHz, without covering the ISM band, and with little gain (~2.8 dBi) |
| 🧪 | Printed quasi-Yagi with Koch dipole (directional) | With Koch (default) it radiates backwards. Straight (iteration 0) and optimized: −9.7 dB and 6.8 dBi on FR4, −11.5 dB and 7.7 dBi on PTFE, with a single mesh |
| 🧪 | 2×2 / 4×4 patch array (directional) | Validation unfinished: on FR4 it resonates 16 % low with η ~22 %; on PTFE there is only one point, not centred (−0.1 dB) |
| 🧪 | Printed loop (small, with capacitor and π network) | Simulated (868 MHz and 2.4 GHz): matches with the computed L network; η ~40–50 %, narrow band |
| 🧪 | V dipole (two wings) | Simulated at 2.4 GHz with a single mesh (wings from 15 to 40°: −16 to −20 dB, 2.4–2.8 dBi); the soldered joint is not modelled |
| 🧪 | Corner reflector (dipole + 2 plates) | A single simulation at 2.4 GHz, with 90° (−14 dB, 11 dBi, η 95 %); still to be repeated with other meshes |
| 🧪 | Normal-mode helix on flex | Simulated at 2.4 GHz without centring: does not match (−2 to −6 dB) |
| 🧪 | Crossed Yagi (two interlocking boards) | Geometry and 3D view only: two boards with two connectors, not simulated from the interface |
| 🧪 | Slot antenna | Simulated at 2.4 GHz on FR4: optimized it reaches −24.7 dB over the whole ISM band (4.8 dBi, η 73 %, a single mesh), but the default values are not those yet. On PTFE it does not match (−3.7 dB) |
| ❌ | Hilbert monopole | Does not work without a π network |
| ❌ | Circularly polarised patch (cut corners) | Neither matches nor gives circular polarization in simulation (FR4: −4 to −6 dB, axial ratio ≥ 6 dB; PTFE: −3.7 dB) |
| ❌ | Patch with U-slot | Does not match in simulation: −4.1 dB on FR4 (η 29 %) and −1.5 dB on PTFE (η 83 %) |
| ❌ | Printed coaxial collinear (COCO) | It neither matches well nor radiates efficiently on FR4 (−4 dB, η 24–35 %) |
| ❌ | Array of 2 bowtie dipoles with a delay line | Simulated (17 Nov): without phase shift it matches (−12 dB, 3.3 dBi), but the delay does not tilt the beam and spoils the match |
| ❌ | Dual-band Yagi (2.4 + 5.8 GHz on one board) | Simulated (24 Nov): matches at 5.8 GHz (−10.5 to −20.5 dB) but not at 2.4 GHz (−1.7 dB in 9 variants): the line section up to the high dipole acts as a stub on the low one |
| ❌ | Annular slot fed by microstrip | Does not match in simulation (−5.6 dB on FR4 and −5.0 dB on PTFE), although it radiates well (~4 dBi, η ≥ 90 %) |

<!-- tipos:fin -->

Options that change the type: “Bands” (868 MHz and 2.4 GHz at once in the Sierpinski, J-pole and IFA), “Construction = modules” in the
collinear, and the antenna **integrated** in your own board (IFA and straight, Koch and meander monopoles). Outside the interface there are test benches in `herramientas/`
(two-port quadrifilar helix, turnstile, tri-band IFA).

</details>

<details>
<summary><b>Substrates: FR4, Rogers, PTFE and flex</b></summary>

| Substrate | εr | tanδ | Thicknesses | Status |
|---|---|---|---|---|
| JLC FR4 | 4.5 | 0.02 | 0.8 / 1.0 / 1.2 / 1.6 mm | the one behind every measured board; εr not settled (4.2–4.55 from the coupons, against the 3D simulation) |
| Rogers RO4350B | 3.66 | 0.0037 | 0.76 / 1.52 mm | thicknesses not confirmed at JLC |
| PTFE (“Teflon”) ZYF255DA, ZYF265D, ZYF300CA-C, ZYF300CA-P | 2.55 / 2.65 / 2.94 / 3.0 | 0.0016–0.0019 | 0.65 / 0.76 / 0.9 / 1.52 / 1.65 mm | [JLC high-frequency page](https://jlcpcb.com/pcb-fabrication/high-frequency-pcb): 2 layers, 1 oz, ENIG, trace and gap ≥ 0.1 mm; εr and tanδ from the laminate maker, unmeasured; 0.76 and 1.52 mm not confirmed at JLC. Nothing built yet |
| Polyimide flex (JLC) | 3.3 | ~0.004 | 25 / 50 µm | [flex capabilities](https://jlcpcb.com/capabilities/flex-pcb-capabilities): no controlled impedance (a 50 Ω microstrip would be 0.06–0.12 mm), so only types with the coax soldered to the antenna work; simulated flat and without coverlay |

With a new substrate, press “Resize to the frequency” and choose the rules “JLC high frequency and flex (0.1 mm)”. The calibrated estimates come from FR4.

</details>

## ⚠️ Known issues

- **The real frequency is not the simulated one**: on the measured boards the minimum is off by −0.8 % to +3.6 %.
- **Patches are narrowband**: no single patch covers the whole 2.4 GHz band.
- **Without a ground plane, the cable is part of the antenna** (dipoles, J-pole).

<details>
<summary><b>Full list</b></summary>

These affect several types or an option. The ones of each type are in the table above and, in more detail, in the interface: they show up when
you pick the type and when you export.

| Topic | What happens |
|---|---|
| The real frequency is not the simulated one | On the measured boards the minimum falls between 0.8 % below and 3.6 % above, and the simulation moves 2–4 % with the mesh. Always measure an antenna before trusting it, and use the tuning options. |
| Cut marks and bridges | On the measured Koch each bridge lowers the frequency by 2–3 %, less than half the 6.3 % the program computes. Measure after every step. |
| Antennas without a ground plane (dipoles, J-pole) | The cable is part of the antenna. The Koch J-pole we built does not match, and this is the most likely cause (unproven): use a short cable and a choke next to the feed. |
| Patches | Narrowband: 40–80 MHz simulated on 1.6 mm FR4 and 21 MHz on the measured board; they do not cover the 83.5 MHz of the 2.4 GHz band. η ~50 % and ~3 dBi on FR4. PTFE raises η to ~90 % and gain to ~7 dBi but does not widen the band: no single patch covers it. |
| Circular polarisation | In simulation only the probe-fed truncated patch, the nearly square patch and the spiral with a coil give it. The turnstile, the line-fed truncated patch and the dual-feed patch do not. |
| IPEX connector | The straight monopole with automatic ground matches poorly (−6.9 dB); with a manual 25 × 40 mm ground it is fine (−14.6 dB). No such problem with SMA. |
| Two bands (J-pole and IFA) | Fragile: with a 1 mm mesh they give −11 dB in both bands; with others the high band drops to −3…−7 dB. Choose the **low** band in the design bar. The two-band Sierpinski is more reliable. Not measured. |
| Yagi with boom | Only with straight elements and direct feed. With a folded dipole or iteration-1 Koch it radiates backwards; the λ/4 transformer leaves ~50 MHz of bandwidth and η ~55 %. |
| Lightening cutouts | On the 2.4 GHz Yagi with the default margin the match drops to −2.3 dB and the beam flips (with 6 mm, −6.0 dB); on the 2.4 GHz panel, −7.8 dB. At 868 MHz and 5.8 GHz they hardly change anything. Simulate before manufacturing. |
| Dipole panel | The tuning does not iterate the frequency: the size is calibrated with the 2×2 at 2.4 and 5.8 GHz; at 5.8 GHz it depends a lot on the mesh and at 868 MHz it has not been simulated. |
| Superdirective antennas and arrays | Narrowband and very sensitive to the mesh and to tolerances; the ones with a component depend on its real value. |
| Loop | Input R of 3–15 Ω: it needs the π network, which the program computes. η 40–50 %. |
| Flex (polyimide) | Simulated flat and without coverlay: dipole, bowtie and J-pole match at 2.4 GHz. Bent or stuck to a surface, the frequency changes. |
| Other bands | At 5.8 GHz 13 types match in simulation with a centred design; at 868 MHz, most monopoles and dipoles. 433 MHz and custom bands have not been simulated. |

The details of every simulation, the mistakes made along the way and the latest campaign (FR4 and PTFE) are in Spanish:
[`CLAUDE.md`](CLAUDE.md), [`RETOMAR.md`](RETOMAR.md), [`docs/desarrollo/campana_18-22-12.md`](docs/desarrollo/campana_18-22-12.md) and
[`docs/desarrollo/historial.md`](docs/desarrollo/historial.md).

</details>

## Installation on Windows

1. Download the ZIP of the latest version from [Releases](https://github.com/sqtactical/chirptenna/releases).
2. Double-click **`instalar.bat`**. It needs no administrator rights.
3. Open the program with the desktop shortcut or **`iniciar.bat`**.

The installer downloads Python and openEMS from their official sites, checking the signature and SHA-256. Step-by-step guide and
troubleshooting: **[INSTALL.en.md](INSTALL.en.md)**. Using each tab, measuring and tuning the antenna: **[MANUAL.en.md](MANUAL.en.md)**.

<details>
<summary><b>Requirements</b></summary>

- 64-bit **Windows 10/11** (development platform; the code only depends on it for default paths).
- **Python 3.13 or 3.14** (openEMS 0.37 wheels only exist for those versions).
- **openEMS v0.37** with its Python wheels (`openEMS`, `CSXCAD`).
- **KiCad 8 or later** (`kicad-cli`, tested with 10) to produce Gerbers and run the DRC. Without
  it, the `.kicad_pcb` and DXF are still exported, but not the Gerbers.
- Optional: a **NanoVNA-H** (DiSlord firmware) for measurements.

</details>

<details>
<summary><b>Everything it does, in detail</b></summary>

1. You pick the antenna type, the band (433, 868, 915 ISM, 1.2 GHz amateur, GPS L1, Iridium, 2.4 GHz, 5.8 GHz or custom; 433 MHz and custom bands are not simulated, and FR4 is very lossy at 5.8 GHz) and the substrate.
2. The program sizes the antenna with formulas **calibrated against earlier simulations** and
   checks JLC's manufacturing rules.
3. Optionally it **simulates it with openEMS** and adjusts its size until it resonates at the
   requested frequency (S11, Smith chart, radiation pattern, gain and efficiency).
4. It exports it: a KiCad test board with an edge-mount SMA or IPEX, Gerbers and drill files for
   JLC, DXF, and a footprint to embed it in another board. It passes KiCad's DRC and prints the
   Chirptenna logo and the labels you choose on the silkscreen (type and frequency, simulation
   result, licence, date, free text…).
5. It can add **post-manufacture tuning** without components: an overlength with cut marks
   labelled in MHz, and segments closed with solder bridges (or an optional π network).
6. It saves each design in **My designs** (`Documents\Chirptenna\disenos`) with its simulation,
   export and measurements, and a **NanoVNA assistant** walks you through calibrating over the
   antenna's range, checking, measuring (also live while you trim) and what to cut or fit in the
   π network, with the measured curve overlaid on the simulated one.
7. Yagis and the panel can have **lightening cutouts**: FR4-free windows between the copper and the
   edge. Simulate them before manufacturing: the frequency rises a little and the lightened 2.4 GHz Yagi stops matching.
8. **Interface in Spanish, English, French and German** (selector in the header; also in the web lite version).
   Languages are `antenas/idiomas/<code>.json` files: adding one means translating a file.
9. **GPU acceleration** (experimental, NVIDIA cards): with an openEMS build that has the GPU engine, simulations
   run ~10 times faster. Frequency, S11 and impedance match the CPU; gain and efficiency come out a little high, so
   confirm the final design on the CPU. How to build it: [`docs/GPU.en.md`](docs/GPU.en.md) (reconstructed guide, not yet verified from scratch).
10. **Puts the antenna on an existing board** (experimental): upload the Gerber .zip, mark the RF pin, and it places the antenna, clears its area, draws the
    50 Ω line, warns about what may cause problems and gives you the Gerbers back. The desktop version also simulates it on your board. None manufactured yet.

</details>

<details>
<summary><b>Command line</b></summary>

**GUI** (http://localhost:8080):

```bash
%LOCALAPPDATA%\antenas\venv\Scripts\python.exe gui/app.py
```

The tabs follow the workflow: **Design → Simulation → Manufacture → Measure → My designs**. Set `CHIRPTENNA_DISENOS` to store designs elsewhere.

**Simulate and tune several designs from the command line**:

```bash
python -m antenas.validar_lote salidas/lote --malla adaptada --hilos 6 monopolo_recto:866.5:normal "dipolo:2441.75:normal:{\"alimentacion\":1}"
```

**Simulation queue** (at most two workers at once):

```bash
python herramientas/cola.py añadir my_job python -m antenas.validar_lote salidas/lote monopolo_koch:2441.75:normal
```

```bash
python herramientas/cola.py trabajar --hilos 6
```

**Recalibrate the estimates** with every simulation done so far:

```bash
python herramientas/calibrar_estimaciones.py
```

**Generate the εr calibration coupons**:

```bash
cd cupon && python generar_cupon.py
```

Simulations are slow: from minutes (2.4 GHz monopoles) to hours (arrays, or anything at 868 MHz
with thin traces). They are cached in `%TEMP%\antenas_sim`.

</details>

<details>
<summary><b>Repository layout</b></summary>

| Folder | Contents |
|---|---|
| `antenas/` | Main package: catalogue (`tipos`), geometry, generators, openEMS simulation, tuning, export, design tips |
| `gui/` | NiceGUI interface |
| `vna/` | NanoVNA control, PC calibration and measurements |
| `cupon/` | εr coupon generator and ring simulations |
| `fase0/` | Initial openEMS validation (dipole and monopole) |
| `referencias/` | Models of commercial antennas, to compare simulation and measurement |
| `herramientas/` | Simulation queue, estimate calibration, diagnostics |
| `analisis/`, `placa_sim/` | Tools to study existing boards from their Gerbers |
| `docs/logo/` | Logo (a cricket with Koch-curve antennae) and the script that draws it |

`salidas/` (exports), `placas/` (third-party Gerbers) and the generated coupons are not in the
repository: they are regenerated with the program.

</details>

## More information

The code and comments are in Spanish.

[Release notes](CHANGELOG.md) · [Roadmap](ROADMAP.md) (Spanish) · [Contributing](CONTRIBUTING.md) · [Real status of each antenna](docs/ESTADO_REAL.md) (Spanish) ·
[GPU acceleration](docs/GPU.en.md)

## Licence

- **Code:** [GNU AGPL v3.0](LICENSE) (v0.1.0-alpha was released under GPL v3.0; later versions, under AGPL).
  You may use, modify and sell it, but if you distribute a modified version **or offer it as a network
  service**, you must publish its source code under the same licence.
- **Designs published by the author** (exported antennas and coupons): [CC BY-NC 4.0](LICENSE-DISENOS.md).
- Designs you generate yourself with the program are yours.
