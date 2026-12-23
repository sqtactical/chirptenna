// Chirptenna: poner una antena en una placa ya hecha (Gerber). La misma página sirve en la web y en el escritorio:
//   web        → calcula Python en el navegador (motor.js, Pyodide); sin simulación.
//   escritorio → la sirve gui/integrar_web.py, que calcula en el ordenador y además simula con openEMS.
// Chirptenna · Copyright (C) 2026 sqtactical · AGPL-3.0
'use strict';

const $ = (id) => document.getElementById(id);
const ESCRITORIO = document.documentElement.dataset.modo === 'escritorio';
const N_ = (s) => s;

// ------------------------------------------------------------------ idioma (mismos catálogos que app.js)
let IDIOMA = 'es';
let TXT = {};
let IDIOMAS = { es: 'Castellano' };
function T(texto, ...args) {
  const t = TXT[texto] || texto;
  return args.length ? t.replace(/\{(\d+)(?::[^}]*)?\}/g, (m, i) => (args[+i] ?? m)) : t;
}
async function cargarIdioma(cod) {
  TXT = {};
  if (cod !== 'es') {
    try { TXT = (await (await fetch(`idiomas/${cod}.json`)).json()).textos || {}; } catch (e) { cod = 'es'; }
  }
  IDIOMA = cod;
  document.documentElement.lang = cod;
  for (const e of document.querySelectorAll('[data-t]')) {
    e.dataset.t ||= e.textContent.replace(/\s+/g, ' ').trim();
    e.textContent = T(e.dataset.t);
  }
  $('privacidad').textContent = ESCRITORIO ? T('Todo se calcula en tu ordenador: el archivo no sale de él.')
    : T('Todo se calcula en tu navegador: el archivo no se envía a ningún sitio.');
}
const MOTOR = [N_('Cargando Python (Pyodide)…'), N_('Cargando numpy y shapely…'), N_('Cargando el generador de Chirptenna…'),
  N_('Cargando ezdxf (DXF)…'), N_('Preparando…')];

// ------------------------------------------------------------------ tema
try { const t = localStorage.getItem('chirptenna-tema'); if (t && t !== 'auto') document.documentElement.dataset.theme = t; } catch (e) { /* nada */ }
$('btn-tema').onclick = () => {
  const d = document.documentElement;
  const oscuro = d.dataset.theme ? d.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  d.dataset.theme = oscuro ? 'light' : 'dark';
  try { localStorage.setItem('chirptenna-tema', d.dataset.theme); } catch (e) { /* nada */ }
};

// ------------------------------------------------------------------ motor: servidor local o Pyodide
let motor = null;
const pendientes = new Map();
let siguiente = 1;
function arrancarMotor() {
  if (ESCRITORIO) { $('carga').hidden = true; return; }
  motor = new Worker('motor.js?api=integrar');
  motor.onmessage = ({ data: m }) => {
    if (m.progreso) { $('carga-texto').textContent = T(m.progreso); $('carga-barra').style.width = `${100 * m.fraccion}%`; return; }
    if (m.fallo) { $('carga').hidden = false; $('carga-texto').textContent = T('No se ha podido cargar el motor: {0}', m.fallo); return; }
    if (m.listo) { $('carga').hidden = true; return; }
    const p = pendientes.get(m.id);
    pendientes.delete(m.id);
    if (p) m.ok ? p[0](m.resultado) : p[1](new Error(m.error));
  };
}
// fn: cargar (con `datos`: ArrayBuffer), calcular, dibujo, sitio, exportar (devuelve {zip, info})
async function llamar(fn, arg = {}, datos = null) {
  const texto = JSON.stringify({ idioma: IDIOMA, ...arg });
  let r;
  if (ESCRITORIO) {
    const cab = { 'X-Chirptenna': '1' };
    const resp = await fetch(`api/integrar/${fn}` + (datos ? `?arg=${encodeURIComponent(texto)}` : ''), { method: 'POST', headers: cab, body: datos || texto });
    if (fn === 'exportar' && resp.headers.get('content-type') === 'application/zip') {
      return { zip: await resp.arrayBuffer(), info: {} };
    }
    r = await resp.json();
  } else {
    r = await new Promise((ok, mal) => {
      const id = siguiente++;
      pendientes.set(id, [ok, mal]);
      motor.postMessage({ id, fn, arg: texto, datos });
    });
  }
  const error = r.error || (r.info && r.info.error);
  if (error) throw new Error(error);
  return r;
}

// ------------------------------------------------------------------ estado
const BANDAS = [['LoRa 868 MHz (EU)', 866.5, 7], ['LoRa 915 MHz (US)', 915, 26], ['433 MHz', 433.92, 1.74], ['GPS L1', 1575.42, 4],
  ['2,4 GHz (LoRa, BLE, WiFi)', 2441.75, 83.5], ['5,8 GHz ISM', 5800, 150]];
const ICONOS = { grave: '⛔', aviso: '⚠️', info: 'ℹ️', ok: '✅' };
let placa = null;            // resumen de la placa cargada
let o = null;                // opciones que se mandan a Python
let r = null;                // último resultado de calcular
let nombre = 'placa';
let modo = 'pin';
let simulado = null;         // resultado de la simulación de estas mismas opciones
let turno = 0;
let vigilando = null;        // simulación en marcha

function el(etiqueta, clase, texto) {
  const e = document.createElement(etiqueta);
  if (clase) e.className = clase;
  if (texto !== undefined) e.textContent = texto;
  return e;
}
let tAviso = null;
function avisar(texto, error = false) {
  $('aviso').textContent = texto;
  $('aviso').className = 'toast' + (error ? ' error' : '');
  $('aviso').hidden = false;
  clearTimeout(tAviso);
  tAviso = setTimeout(() => { $('aviso').hidden = true; }, 5000);
}
function opciones(select, pares, valor) {
  select.replaceChildren(...pares.map(([v, t]) => { const e = el('option', '', t); e.value = v; return e; }));
  if (valor !== undefined) select.value = valor;
}

// ------------------------------------------------------------------ cargar la placa
async function abrir(archivo) {
  if (!archivo) return;
  $('error-subir').textContent = '';
  if (archivo.size > 60e6) { $('error-subir').textContent = T('El archivo es demasiado grande.'); return; }
  $('soltar').classList.add('ocupado');
  try {
    placa = await llamar('cargar', {}, await archivo.arrayBuffer());
  } catch (e) {
    $('error-subir').textContent = e.message;
    return;
  } finally { $('soltar').classList.remove('ocupado'); $('archivo').value = ''; }
  nombre = archivo.name.replace(/\.zip$/i, '').replace(/[^\p{L}\p{N}_.-]+/gu, '_') || 'placa';
  o = { ...placa.opciones, sustrato: placa.sustrato };
  r = null; simulado = null;
  $('subir').hidden = true;
  $('trabajo').hidden = false;
  $('nombre-placa').textContent = nombre;
  pintarListas(4);
  $('caja-href').hidden = placa.capas <= 2;
  for (const c of ['red_pi', 'borrar_rf']) $(c).checked = o[c];
  for (const c of ['hueco', 'h_ref']) $(c).value = o[c];
  $('sim-res').replaceChildren(); $('sim-log').hidden = true;
  $('estado-exportar').textContent = '';
  pintarCandidatos();
  pintarMedidas();
  dibujarPlaca();
  verCara('T');
  ponerModo('pin');
  if (placa.pines_rf.length === 1) marcarPin(placa.pines_rf[0]);
  else calcular();
}
$('archivo').onchange = (e) => abrir(e.target.files[0]);
for (const ev of ['dragover', 'dragleave', 'drop']) {
  $('soltar').addEventListener(ev, (e) => {
    e.preventDefault();
    $('soltar').classList.toggle('encima', ev === 'dragover');
    if (ev === 'drop') abrir(e.dataTransfer.files[0]);
  });
}
$('btn-otra').onclick = () => { $('trabajo').hidden = true; $('subir').hidden = false; };

function pintarListas(banda) {
  $('datos-placa').textContent = T('{0} × {1} mm · {2} capas · {3} taladros', placa.ancho, placa.alto, placa.capas, placa.taladros);
  opciones($('sustrato'), placa.sustratos, o.sustrato);
  opciones($('tipo'), placa.tipos.map((t) => [t.clave, t.nombre]), o.tipo);
  opciones($('banda'), [...BANDAS.map(([t], i) => [i, T(t)]), ['', T('Otra')]], banda);
}
function pintarCandidatos() {
  $('candidatos').replaceChildren(...placa.pines_rf.map((p) => {
    const b = el('button', 'secundario pequeno', `${p.pin ? p.pin.replace('_', ' · ') + ' · ' : ''}${p.nombre}`);
    b.onclick = () => marcarPin(p);
    return b;
  }));
}
function marcarPin(p) {
  o.pad = [p.x, p.y]; o.cara = p.cara; o.puntos = null; o.sitio = null;
  verCara(p.cara);
  ponerModo('antena');
  calcular();
}
function pintarMedidas() {
  const t = placa.tipos.find((x) => x.clave === o.tipo);
  $('medidas').replaceChildren(...t.medidas.map((m) => {
    const l = el('label');
    const i = el('input');
    Object.assign(i, { type: 'number', step: 0.1, min: m.minimo, max: m.maximo, value: o.parametros[m.nombre] ?? '' });
    i.placeholder = r && r.parametros ? (+r.parametros[m.nombre]).toFixed(2) : '';
    i.onchange = () => {
      o.parametros = { ...o.parametros };
      if (i.value === '') delete o.parametros[m.nombre]; else o.parametros[m.nombre] = +i.value;
      calcular();
    };
    l.append(el('span', '', m.etiqueta), i);
    return l;
  }));
}

// ------------------------------------------------------------------ calcular (solo cuenta la última petición)
async function calcular() {
  const mio = ++turno;
  simulado = null;
  $('calculando').hidden = false;
  try {
    const nuevo = await llamar('calcular', { id: placa.id, opciones: o });
    if (mio !== turno) return;
    r = nuevo;
    pintar();
  } catch (e) {
    if (mio === turno) avisar(e.message, true);
  } finally { if (mio === turno) $('calculando').hidden = true; }
}
function cambiar(campos) { Object.assign(o, campos); calcular(); }

$('banda').onchange = () => {
  const b = BANDAS[$('banda').value];
  $('banda-otra').hidden = $('banda').value !== '';
  if ($('banda').value === '') { $('f').value = o.f_MHz; $('bw').value = o.bw_MHz; return; }
  cambiar({ f_MHz: b[1], bw_MHz: b[2], parametros: {}, sitio: null, puntos: null });
};
for (const [id, campo] of [['f', 'f_MHz'], ['bw', 'bw_MHz']]) $(id).onchange = () => { if (+$(id).value > 0) cambiar({ [campo]: +$(id).value, parametros: {}, puntos: null }); };
$('sustrato').onchange = () => cambiar({ sustrato: $('sustrato').value, parametros: {} });
$('tipo').onchange = () => { o.parametros = {}; o.tipo = $('tipo').value; pintarMedidas(); cambiar({ sitio: null, puntos: null }); };
for (const id of ['hueco', 'h_ref']) $(id).onchange = () => { if ($(id).checkValidity() && $(id).value) cambiar({ [id]: +$(id).value }); };
for (const id of ['red_pi', 'borrar_rf']) $(id).onchange = () => cambiar({ [id]: $(id).checked, puntos: null });
$('btn-auto').onclick = () => cambiar({ sitio: null, puntos: null });
$('btn-ruta').onclick = () => cambiar({ puntos: null });
$('btn-espejo').onclick = () => { if (r && r.sitio) cambiar({ sitio: { ...r.sitio, espejo: !r.sitio.espejo }, puntos: null }); };

const PISTAS = { pin: N_('Pincha en el pad de la salida de antena del chip o del módulo.'),
  antena: N_('Pincha en un borde de la placa para llevar allí la antena. Arrastra los puntos de la línea para moverla.'),
  masa: N_('Pincha en cualquier punto de la masa.') };
function ponerModo(m) {
  modo = m;
  for (const b of document.querySelectorAll('[data-modo-clic]')) b.classList.toggle('activo', b.dataset.modoClic === m);
  $('pista').textContent = T(PISTAS[m]) + ' ' + T('Rueda: zoom · arrastrar: mover · doble clic: encajar.');
}
for (const b of document.querySelectorAll('[data-modo-clic]')) b.onclick = () => ponerModo(b.dataset.modoClic);

// ------------------------------------------------------------------ dibujo
const SVG = 'http://www.w3.org/2000/svg';
let svg = null, caja = null, vis = null, cara = 'T';
function nodo(n, atr = {}) { const e = document.createElementNS(SVG, n); for (const k in atr) e.setAttribute(k, atr[k]); return e; }
function dibujarPlaca() {
  svg = nodo('svg', { class: 'svg-placa' });
  const g = nodo('g', { transform: 'scale(1,-1)' });
  const fondo = nodo('g');
  fondo.innerHTML = placa.svg;            // lo genera Python solo con números: no lleva textos del archivo
  g.append(fondo, nodo('g', { class: 'nuevo' }), nodo('g', { class: 'marcas' }), nodo('g', { class: 'puntos' }));
  svg.append(g);
  $('vista').replaceChildren(svg);
  encajar();
  svg.addEventListener('wheel', rueda, { passive: false });
  svg.addEventListener('pointerdown', bajar);
  svg.addEventListener('dblclick', encajar);
}
function encajar() {
  const [x0, y0, x1, y1] = placa.caja, m = Math.max(x1 - x0, y1 - y0) * 0.04;
  vis = [x0 - m, -y1 - m, x1 - x0 + 2 * m, y1 - y0 + 2 * m];
  ponerVista();
}
function ponerVista() { svg.setAttribute('viewBox', vis.join(' ')); svg.style.setProperty('--px', vis[2] / Math.max(svg.clientWidth, 300)); }
function aMm(e) {
  const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.getScreenCTM().inverse());
  return [p.x, -p.y];
}
function rueda(e) {
  e.preventDefault();
  const k = e.deltaY > 0 ? 1.2 : 1 / 1.2, [x, y] = aMm(e);
  if (vis[2] * k < 1 || vis[2] * k > 20 * (placa.caja[2] - placa.caja[0])) return;
  vis = [x + (vis[0] - x) * k, -y + (vis[1] + y) * k, vis[2] * k, vis[3] * k];
  ponerVista();
}
function bajar(e) {
  if (e.button) return;
  const punto = e.target.closest('[data-punto]'), medio = e.target.closest('[data-medio]');
  const x0 = e.clientX, y0 = e.clientY, v0 = [...vis], esc = svg.getScreenCTM().a;
  let movido = false, i = -1, pts = null;
  if (punto || medio) {
    pts = r.puntos.map((p) => [...p]);
    i = +(punto ? punto.dataset.punto : medio.dataset.medio);
    if (medio) pts.splice(i, 0, aMm(e));
  }
  svg.setPointerCapture(e.pointerId);
  svg.onpointermove = (ev) => {
    if (!movido && Math.hypot(ev.clientX - x0, ev.clientY - y0) < 4) return;
    movido = true;
    if (pts) {
      pts[i] = aMm(ev).map((v) => +v.toFixed(3));
      pintarPuntos(pts);
    } else {
      vis[0] = v0[0] - (ev.clientX - x0) / esc; vis[1] = v0[1] - (ev.clientY - y0) / esc;
      ponerVista();
    }
  };
  svg.onpointerup = svg.onpointercancel = (ev) => {
    svg.onpointermove = svg.onpointerup = svg.onpointercancel = null;
    if (ev.type === 'pointercancel') { if (r) pintarPuntos(r.puntos || []); return; }
    if (movido && pts) cambiar({ puntos: pts, sitio: r.sitio });
    else if (!movido && !pts) clic(aMm(ev));
  };
  if (punto) {                          // doble clic en un punto: se quita
    punto.ondblclick = (ev) => { ev.stopPropagation(); cambiar({ puntos: r.puntos.filter((_, j) => j !== i), sitio: r.sitio }); };
  }
}
async function clic([x, y]) {
  if (modo === 'pin') { o.pad = [x, y]; o.cara = cara; cambiar({ puntos: null, sitio: null }); return; }
  try {
    if (modo === 'antena') cambiar({ sitio: await llamar('sitio', { id: placa.id, x, y, espejo: r && r.sitio && r.sitio.espejo }), puntos: null });
    else {
      o.masa = [x, y, cara];
      Object.assign(placa, await llamar('dibujo', { id: placa.id, opciones: o }));
      const v = vis; dibujarPlaca(); vis = v; ponerVista(); verCara(cara); ponerModo('pin'); calcular();
    }
  } catch (e) { avisar(e.message, true); }
}
function verCara(c) {
  cara = c;
  svg.classList.toggle('ver-inf', c === 'B');
  // el grupo de la cara que se mira va encima
  const f = svg.querySelector('g > g'), g = f.querySelector(c === 'B' ? '.inf' : '.sup');
  if (g) f.insertBefore(g, f.querySelector('.taladro'));
  for (const b of document.querySelectorAll('[data-cara]')) b.classList.toggle('activo', b.dataset.cara === c);
}
for (const b of document.querySelectorAll('[data-cara]')) b.onclick = () => verCara(b.dataset.cara);

function pintarPuntos(pts) {
  const g = svg.querySelector('.puntos');
  g.replaceChildren();
  if (!r || !r.camino) return;
  const cam = [r.camino[0], ...pts, ...r.camino.slice(-2)];
  g.append(nodo('polyline', { points: cam.map((p) => p.join(',')).join(' '), class: 'eje' }));
  for (let i = 0; i <= pts.length; i++) {
    const a = cam[i], b = cam[i + 1];
    if (Math.hypot(a[0] - b[0], a[1] - b[1]) > 2) g.append(nodo('circle', { cx: (a[0] + b[0]) / 2, cy: (a[1] + b[1]) / 2, class: 'medio', 'data-medio': i }));
  }
  pts.forEach((p, i) => g.append(nodo('circle', { cx: p[0], cy: p[1], class: 'punto', 'data-punto': i })));
}
function pintar() {
  svg.querySelector('.nuevo').innerHTML = r.dibujo;
  pintarPuntos(r.puntos || []);
  pintarMedidas();
  $('estado-pin').textContent = r.pin ? T('Pin elegido: {0}', [r.pin.pin.replace('_', ' · '), r.pin.nombre].filter(Boolean).join(' · ') || `${r.pin.x}, ${r.pin.y} mm`)
    : T('Ningún pin elegido.');
  const i = r.info;
  $('medidas-linea').textContent = i.largo_linea_mm === undefined ? '' : T('Línea de 50 Ω: {0} mm de ancho, hueco de {1} mm, {2} mm de largo, {3} dB de pérdida · {4} vías de masa nuevas · antena de {5} × {6} mm',
    i.ancho_linea_mm, i.hueco_mm, i.largo_linea_mm, i.perdida_dB, i.vias, i.antena_mm[0], i.antena_mm[1]);
  $('btn-exportar').disabled = !r.ok || !r.pin;
  $('btn-simular').disabled = !!vigilando || !r.camino;
  $('estado-exportar').textContent = r.pin && !r.ok ? T('Corrige antes los problemas marcados con ⛔.') : '';
  pintarDiagnostico();
}
function pintarDiagnostico() {
  const orden = { grave: 0, aviso: 1, ok: 2, info: 3 };
  const filas = [...(simulado ? simulado.diagnostico : []), ...r.diagnostico.filter((d) => !(simulado && d.codigo === 'sin_simular'))]
    .sort((a, b) => orden[a.nivel] - orden[b.nivel]);
  const marcas = svg.querySelector('.marcas');
  marcas.replaceChildren();
  $('diagnostico').replaceChildren(...filas.map((d) => {
    const li = el('li', 'n-' + d.nivel);
    li.dataset.icono = ICONOS[d.nivel];
    li.append(el('strong', '', d.titulo), el('span', '', d.detalle));
    const sol = ESCRITORIO && d.codigo === 'sin_simular' ? T('Simúlala aquí abajo y mide la primera placa antes de fabricar más.') : d.solucion;
    if (sol) li.append(el('span', 'solucion', sol));
    if (d.donde) {
      const c = nodo('circle', { cx: d.donde[0], cy: d.donde[1], class: 'marca n-' + d.nivel });
      if (d.nivel !== 'info') marcas.append(c);
      const b = el('button', 'enlace', T('Ver en la placa'));
      b.onclick = () => {
        const lado = Math.max(12, (placa.caja[2] - placa.caja[0]) / 4), k = vis[3] / vis[2];
        vis = [d.donde[0] - lado / 2, -d.donde[1] - lado * k / 2, lado, lado * k];
        ponerVista();
        $('vista').scrollIntoView({ block: 'nearest', behavior: 'smooth' });
      };
      li.append(b);
    }
    return li;
  }));
}

// ------------------------------------------------------------------ exportar
$('btn-exportar').onclick = async () => {
  $('btn-exportar').disabled = true;
  $('estado-exportar').textContent = T('Preparando y comprobando los Gerber…');
  try {
    const texto = simulado ? T('Simulada en esta placa: resuena en {0} MHz con {1} % de eficiencia. Sin componentes, batería ni caja.', simulado.f_MHz, simulado.eficiencia_pct) : null;
    const { zip } = await llamar('exportar', { id: placa.id, opciones: { ...o, sitio: r.sitio }, nombre, simulado: texto });
    const a = el('a');
    a.href = URL.createObjectURL(new Blob([zip], { type: 'application/zip' }));
    a.download = `${nombre}_chirptenna.zip`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
    $('estado-exportar').textContent = T('Descargado. Se ha vuelto a leer: sin cortos ni pistas cortadas. Míralo en un visor de Gerber antes de pedirlo.');
  } catch (e) { $('estado-exportar').textContent = e.message; } finally { $('btn-exportar').disabled = false; }
};

// ------------------------------------------------------------------ simular (solo escritorio)
async function local(ruta, cuerpo) {
  const resp = await fetch('api/integrar/' + ruta, { method: 'POST', headers: { 'X-Chirptenna': '1' }, body: JSON.stringify({ idioma: IDIOMA, ...cuerpo }) });
  const d = await resp.json();
  if (d.error) throw new Error(d.error);
  return d;
}
$('btn-simular').onclick = async () => {
  const de = turno;
  try {
    const { trabajo } = await local('simular', { id: placa.id, opciones: { ...o, sitio: r.sitio }, precision: $('sim-rapida').checked ? 'rapida' : 'normal',
      ajustar: $('sim-ajustar').checked, comparar: $('sim-comparar').checked });
    $('sim-log').hidden = false; $('sim-log').textContent = ''; $('sim-res').replaceChildren();
    simulando(true);
    vigilando = trabajo;
    while (vigilando === trabajo) {
      await new Promise((ok) => setTimeout(ok, 1000));
      const e = await local('estado', { trabajo });
      $('sim-log').textContent = e.lineas.slice(-12).join('\n');
      if (e.fin) { vigilando = null; if (e.resultado) terminar(e.resultado, de); }
    }
  } catch (e) { avisar(e.message, true); }
  vigilando = null;
  simulando(false);
};
$('btn-parar').onclick = () => { if (vigilando) local('parar', { trabajo: vigilando }).catch((e) => avisar(e.message, true)); };
function simulando(si) { $('btn-simular').disabled = si; $('btn-parar').hidden = !si; }

async function terminar(s, de) {
  if (!s.ok) { avisar(s.error, true); return; }
  const cambiado = de !== turno;            // la placa o las opciones han cambiado mientras simulaba
  const cont = $('sim-res');
  const tabla = el('table', 'info');
  const fila = (a, b) => { const tr = el('tr'); tr.append(el('td', '', a), el('td', '', b)); tabla.append(tr); };
  fila(T('Resonancia'), `${s.f_MHz} MHz`);
  fila(T('Banda a −10 dB'), s.banda_MHz ? `${s.banda_MHz[0]}–${s.banda_MHz[1]} MHz` : T('no llega'));
  fila(T('Peor S11 en tu banda'), `${s.peor_banda_dB} dB`);
  fila(T('Eficiencia de la antena'), `${s.eficiencia_pct} %`);
  fila(T('Ganancia (con la pérdida de la línea)'), `${s.ganancia_dBi} dBi`);
  if (s.ideal) fila(T('Con una masa perfecta'), `${s.ideal.f_MHz} MHz · ${s.ideal.eficiencia_pct} %`);
  if (s.red) fila(T('Red en π que la corrige'), `Z1 = ${s.red.serie} · ${s.red.posicion} = ${s.red.derivacion} (${s.red.s11_dB} dB)`);
  cont.replaceChildren(tabla, grafica(s));
  for (const a of s.avisos) cont.append(el('p', 'aviso pequeno', a));
  if (cambiado) { cont.prepend(el('p', 'aviso pequeno', T('Has cambiado algo mientras simulaba: este resultado es de la versión anterior.'))); return; }
  if (s.historial.length) {
    o.parametros = { ...o.parametros, ...s.parametros };
    o.sitio = r.sitio;
    await calcular();
    avisar(T('Medida ajustada con la simulación.'));
  }
  simulado = s;
  pintarDiagnostico();
}
function grafica(s) {
  const W = 560, H = 240, m = [40, 10, 28, 10], f = s.curva.f_MHz, x0 = f[0], x1 = f[f.length - 1];
  const X = (v) => m[0] + (v - x0) / (x1 - x0) * (W - m[0] - m[1]), Y = (v) => m[3] + Math.min(Math.max(-v, 0), 30) / 30 * (H - m[2] - m[3]);
  const g = nodo('svg', { viewBox: `0 0 ${W} ${H}`, class: 'grafica', role: 'img', 'aria-label': 'S11' });
  const b0 = Math.max(x0, o.f_MHz - o.bw_MHz / 2), b1 = Math.min(x1, o.f_MHz + o.bw_MHz / 2);
  g.append(nodo('rect', { x: X(b0), y: m[3], width: Math.max(1.5, X(b1) - X(b0)), height: H - m[2] - m[3], class: 'g-banda' }));
  for (const v of [0, -10, -20, -30]) {
    g.append(nodo('line', { x1: m[0], x2: W - m[1], y1: Y(v), y2: Y(v), class: 'g-reja' }));
    const t = nodo('text', { x: m[0] - 5, y: Y(v) + 4, 'text-anchor': 'end' }); t.textContent = v; g.append(t);
  }
  for (let i = 0; i <= 4; i++) {
    const v = x0 + (x1 - x0) * i / 4, t = nodo('text', { x: X(v), y: H - 9, 'text-anchor': i === 4 ? 'end' : 'middle' });
    t.textContent = `${Math.round(v)}${i === 4 ? ' MHz' : ''}`; g.append(t);
  }
  const curva = (ys, c) => g.append(nodo('polyline', { points: ys.map((v, i) => `${X(f[i]).toFixed(1)},${Y(v).toFixed(1)}`).join(' '), class: c }));
  if (s.ideal) curva(s.ideal.s11_dB, 'g-ideal');
  curva(s.curva.s11_dB, 'g-curva');
  const caja = el('div');
  const ley = el('p', 'sec pequeno');
  ley.append(el('span', 'ley ley-curva', T('S11 en tu placa')));
  if (s.ideal) ley.append(el('span', 'ley ley-ideal', T('con una masa perfecta')));
  caja.append(g, ley);
  return caja;
}

// ------------------------------------------------------------------ arranque
$('idioma').onchange = async () => {
  await cargarIdioma($('idioma').value);
  try { localStorage.setItem('chirptenna-idioma', IDIOMA); } catch (e) { /* nada */ }
  if (placa && !$('trabajo').hidden) {
    Object.assign(placa, await llamar('listas'));
    pintarListas($('banda').value);
    ponerModo(modo);
    calcular();
  }
};
(async () => {
  arrancarMotor();
  try { IDIOMAS = await (await fetch('idiomas/idiomas.json')).json(); } catch (e) { /* solo castellano */ }
  let cod = new URLSearchParams(location.search).get('idioma');
  if (!ESCRITORIO) { try { cod = cod || localStorage.getItem('chirptenna-idioma'); } catch (e) { /* nada */ } cod = cod || (navigator.language || 'es').slice(0, 2); }
  await cargarIdioma(cod in IDIOMAS ? cod : 'es');
  opciones($('idioma'), Object.entries(IDIOMAS), IDIOMA);
  $('tarjeta-sim').hidden = !ESCRITORIO;
  if (ESCRITORIO) $('volver').href = '/';
})();
