# Estudio: antenas RFID (lector TX/RX y etiqueta)

Estudio de viabilidad del 02-12. **Sin simular ni medir nada**: las cifras de normativa y de equipos salen de memoria y hay que comprobarlas
antes de diseñar con ellas.

## Estado (02-12)

Hecho tras el estudio (a petición del usuario: «ponte con 868 y con LF y HF/NFC»):

- `antenas/rfid.py`: bobinas (Mohan, lámina de corriente; R con pelicular ×2 de proximidad; C parásita; condensador E24; Q; mutua por Neumann; alcance
  por campo H) y etiqueta (τ, Friis, generador del dipolo con meandros y bucle).
- Tipos **`bobina_nfc`** (13,56 MHz; se calcula, `info['sin_simulacion']`) y **`etiqueta_uhf`** (868/915 MHz; puerto de 50 Ω en el hueco del chip),
  en la galería, grupo «RFID y NFC», con DRC de KiCad limpio, miniaturas, textos en/fr/de y bandas «RFID UHF Europa» y «RFID HF / NFC».
- `herramientas/bobina_rfid.py` (análisis, LF, acoplo lector–etiqueta) y `herramientas/etiqueta_uhf.py` (`--una` y optimización bayesiana por alcance
  en el peor punto de la banda). `pruebas/test_rfid.py`.
- **LF (125–134 kHz) no entra como tipo**: con C = 1 nF hacen falta 1,4 mH y una espiral impresa de 150 mm y 40 vueltas da ~0,32 mH (22 %). Hace falta
  ferrita o hilo bobinado; solo queda como cálculo (`bobina_rfid.py --frecuencia 0.134 --maximo 150`).
- Pendiente: simular la etiqueta (encolada: `--una`, luego 45 puntos en FR4 y en flex de 50 µm), lector UHF (parche CP a 868 con PTFE) y aislamiento
  TX–RX, y comprobar con una bobina real la L y la capacidad parásita (las del cálculo son estimaciones).

## 1. Qué es «RFID» aquí: cuatro bandas, dos mundos

| Banda | Frecuencia | Acoplo | ¿Lo cubre el simulador? |
|---|---|---|---|
| LF | 125–134 kHz | inductivo (bobina) | No |
| HF / NFC | 13,56 MHz | inductivo (bobina) | No: openEMS no es práctico (ideas.md I10); se haría analítico |
| **UHF** | **865–868 MHz (UE), 902–928 MHz (EE. UU.)** | radiado (campo lejano) | **Sí: 868 y 915 MHz ya están en `presentacion.BANDAS`** |
| Microondas | 2,45 GHz | radiado | Sí |

Lo que encaja con el generador es **UHF**. LF y HF son bobinas y entrarían como módulo de cálculo aparte (I10).

## 2. Dos antenas distintas

### 2.1 Lector (el «TX/RX» de la petición)
- **Polarización circular**: la etiqueta puede estar girada en cualquier ángulo; con lineal se pierden 3 dB o más según la orientación.
- Ganancia típica de 6–9 dBic y haz de 60–70°. Banda: 3 MHz en la UE (fácil) o 26 MHz en EE. UU. (el 2,9 %: un parche en FR4 no llega).
- **Monostática** (una antena, TX y RX): el circulador o acoplador deja pasar parte del TX al RX; lo que cuenta es la pérdida de retorno de
  la antena (≥ 15–20 dB) porque el reflejo del TX es una interferencia que ahoga la respuesta de la etiqueta.
- **Biestática** (dos antenas, una TX y otra RX): hay que medir el aislamiento S21 entre ellas (≥ 30 dB). Es el caso de «meter TX y RX»
  como pareja: depende de la separación, de la orientación y de la masa común.
- Candidatas que ya tenemos: `parche_cp` (2,4 GHz, escalable), `torniquete`, `espiral` (RHCP con bobina de ajuste), hélice
  cuadrifilar. Sin simular ninguna a 868/915 MHz.

### 2.2 Etiqueta (tag)
- El chip no es de 50 Ω: tiene una impedancia compleja (del orden de 10 − j150 Ω; **comprobar la hoja de datos del chip concreto**). La antena
  debe ser el **conjugado**, no 50 Ω.
- La figura de mérito no es el S11 sino el **coeficiente de transferencia de potencia** τ = 4·Rc·Ra / |Zc + Za|² y el alcance de lectura
  por Friis: r = (λ / 4π) · √(EIRP · G · τ / P_umbral).
- Formas habituales: dipolo con meandros y adaptación en T o bucle inductivo en «L»; sobre sustratos finos (nuestro «Flex PI» entra).
- Para nosotros, **no hace falta un puerto complejo en la FDTD**: se simula con puerto de 50 Ω, se saca la Z de entrada de la antena y τ
  se calcula por circuito, igual que ya hacemos con la bobina de la espiral (`simulacion.aplicar_bobina_serie`).

## 3. Qué haría falta en el código

1. **Etiqueta UHF** (tipo nuevo, p. ej. `etiqueta_uhf`): dipolo con meandros y T-match, parámetros de largo, meandro, T y paso de pista;
   entrada de Z del chip (R + jX) y de la potencia umbral; salida: τ(f), alcance estimado y banda donde el alcance cae a la mitad.
   Es el tipo más barato: reutiliza `dipolos`/meandro y `ajuste`.
2. **Lector**: tipo `parche_cp` a 868/915 con sustrato grueso o de baja pérdida, **más** una simulación de **dos puertos** (aislamiento
   TX–RX en biestática). Hay precedente de dos puertos (`helice_flex`, `hibrido_cuadrifilar`), no en el flujo principal.
3. **Métricas nuevas** en `resultado.json`: τ, alcance, aislamiento. Textos con `tr(...)`, i18n en/fr/de, y los dos README, `guia`,
   `problemas`, miniaturas y `ESTADO_REAL.md` (ver lección 93 para la lista de pasos de un tipo nuevo).
4. **NFC/HF**: módulo analítico aparte (inductancia de la espiral, capacidad de sintonía, Q), como propone I10.

## 4. Riesgos y costes

- **Regla del ROADMAP**: no se añaden tipos nuevos hasta medir las placas de la fase 1. Hay que decidir si esto es una excepción.
- A 868 MHz las placas son grandes (un parche en FR4 ronda los 8–9 cm de lado) y las simulaciones, lentas (lección 28 y 75).
- El FR4 pierde (η 35–50 % en parches): para un lector se necesita PTFE o un sustrato grueso, o el alcance sale corto.
- Sin el chip real y su impedancia, τ es una suposición: pedir el modelo de chip al usuario (Impinj Monza, NXP UCODE…).
- La etiqueta sobre un objeto (metal, líquido, cuerpo) se desadapta; el simulador de entorno (`entorno.py`) permite probarlo.

## 5. Propuesta por pasos

| Paso | Qué | Coste |
|---|---|---|
| 1 | Etiqueta UHF: tipo con τ por circuito y alcance de Friis; simular a 868 y 915 MHz en FR4 fino y en flex | medio (1–2 días) |
| 2 | Lector: simular `parche_cp` y `espiral` a 868/915 MHz y medir banda, AR y η | bajo (barridos) |
| 3 | Aislamiento TX–RX de dos antenas (dos puertos) | medio |
| 4 | Bobina NFC analítica (I10) | bajo |

Pendiente de decidir con el usuario: banda (UE o EE. UU.), chip de la etiqueta, y si el lector es mono o biestático.
