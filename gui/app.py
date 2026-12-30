"""Interfaz gráfica de Chirptenna (NiceGUI, se abre en el navegador).

Chirptenna · Copyright (C) 2026 sqtactical · Software libre bajo la GNU AGPL v3.0 (ver LICENSE).

Uso: python gui/app.py   ->   http://localhost:8080

Organización por fases: una barra fija con el diseño (nombre, tipo y banda) y pestañas
Diseño → Simulación → Fabricar → Medir → Mis diseños. Los diseños se guardan en
Documentos\\Chirptenna\\disenos (módulo `antenas.biblioteca`).
"""
import os
import sys
import contextlib
import json
import asyncio
import time
import threading
import subprocess
import tempfile

import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from gui import sin_orjson   # noqa: E402,F401   (antes que nicegui: orjson tiene avisos de seguridad)
from nicegui import app, ui, run, background_tasks   # noqa: E402

from antenas import tipos, vista, fabricacion, exportar, consejos, graficas, ajuste, biblioteca, problemas   # noqa: E402
from antenas import guia, gpu, entorno, importar_kicad, informe, diagrama, carcasa, plastico, vista_carcasa   # noqa: E402
from antenas import i18n, simular_matlab, vista3d   # noqa: E402
from gui import integrar_web   # noqa: E402
from antenas.i18n import tr   # noqa: E402
from antenas import __version__   # noqa: E402
from antenas.materiales import ancho_microstrip, eps_eff_microstrip   # noqa: E402

sys.path.insert(0, os.path.join(RAIZ, 'vna'))   # driver del NanoVNA y calibración del PC
from antenas.simulacion import PRECISIONES   # noqa: E402
from antenas import simulacion   # noqa: E402
from antenas.materiales import SUSTRATOS, SUSTRATO_POR_DEFECTO   # noqa: E402
from antenas import materiales   # noqa: E402

DIR_SALIDAS = os.path.join(RAIZ, 'salidas')
integrar_web.registrar(app)          # /integrar/: poner una antena en una placa ya hecha (Gerber)
URL_PROYECTO = 'https://github.com/sqtactical/chirptenna'
# Si publicas una versión modificada como servicio por red, la AGPL-3.0 te obliga a ofrecer su código:
# cambia URL_PROYECTO por la dirección de tu código.
LOGO = os.path.join(RAIZ, 'docs', 'logo', 'chirptenna.png')
# Bandas, serigrafía, etiquetas y formatos: compartidos con la versión web (antenas/presentacion.py)
from antenas import presentacion   # noqa: E402
from antenas.presentacion import (BANDAS, SERIGRAFIA_OPCIONES, LOGO_OPCIONES, AVISO_SIN_LOGO,   # noqa: E402
                                  SERIGRAFIA_DEFECTO)

estado = {
    'clave': 'monopolo_koch',
    'sustrato': SUSTRATO_POR_DEFECTO,
    'reglas': fabricacion.REGLAS_POR_DEFECTO,
    'f_MHz': 2441.75,
    'bw_MHz': 83.5,
    'params': tipos.CATALOGO['monopolo_koch'].defectos(),
    'antena': None,
    'diseno': None,          # nombre del diseño abierto de la biblioteca (None = sin guardar)
    'sucio': False,          # hay cambios sin guardar
}

estado['serigrafia'] = dict(SERIGRAFIA_DEFECTO)
estado['carcasa'] = dict(carcasa.DEFECTO, simular=False)
_banda_de = presentacion.banda_de
ICONOS_CONSEJO = {'banda': ('podcasts', 'deep-orange'), 'diseño': ('lightbulb', 'amber-8'),
                  'montaje': ('construction', 'blue-grey'), 'medida': ('straighten', 'teal'),
                  'integración': ('developer_board', 'indigo-5')}


def _opcion_sustrato(nombre):
    """Opción del selector de sustrato: el propio nombre, o «Personalizado» si lo es."""
    from antenas import materiales
    return materiales.PERSONALIZADO if materiales.es_personalizado(nombre) else nombre


def _pers_inicial(nombre, i, defecto):
    """Valor inicial (0 εr, 1 tanδ, 2 grosor) de los campos del sustrato personalizado: el del diseño abierto o el de un PTFE típico."""
    from antenas import materiales
    v = materiales.valores_personalizado(nombre)
    return v[i] if v else defecto


def _titulo_card(texto, icono=None):
    with ui.row().classes('items-center gap-1 no-wrap'):
        if icono:
            ui.icon(icono).classes('icono-titulo')
        ui.label(texto).classes('text-subtitle1 text-weight-medium')


PESTANAS_URL = ('galeria', 'diseno', 'simulacion', 'fabricar', 'medir', 'disenos')
DIR_MINIATURAS = os.path.join(RAIZ, 'antenas', 'miniaturas')
COLOR_ESTADO = {'medida': 'positive', 'validada': 'positive', 'parcial': 'orange-8', 'pendiente': 'orange-8', 'no_funciona': 'negative'}


def _orden_galeria():
    """Claves de los tipos en el orden de la galería (por grupo de uso)."""
    orden = [g[0] for g in guia.GRUPOS]
    return sorted(tipos.CATALOGO, key=lambda k: orden.index(guia.info_tipo(k)[0]))


def _etiqueta_tipo(clave):
    """Etiqueta del selector de tipos: «nombre|resumen|estado|comentario» (la parte el slot de la lista)."""
    est, comentario = problemas.estado(clave)
    return '|'.join([tr(tipos.CATALOGO[clave].nombre), tr(guia.info_tipo(clave)[1]), est, tr(comentario),
                     tr(problemas.ESTADO_TEXTO[est])])


def _miniatura(clave):
    """SVG de la galería (antenas/miniaturas, generadas con herramientas/generar_miniaturas.py)."""
    ruta = os.path.join(DIR_MINIATURAS, f'{clave}.svg')
    if os.path.exists(ruta):
        with open(ruta, encoding='utf-8') as fh:
            return fh.read()
    from antenas import miniaturas
    return miniaturas.svg(clave)


# Lista desplegable de tipos con descripción y estado (Quasar): la etiqueta lleva los campos separados por «|»
SLOT_OPCION_TIPO = r'''
<q-item v-bind="props.itemProps">
  <q-item-section>
    <q-item-label>
      {{ props.opt.label.split('|')[0] }}
      <q-badge v-if="props.opt.label.split('|')[2] !== 'validada'" class="q-ml-xs"
               :color="{medida: 'positive', no_funciona: 'negative'}[props.opt.label.split('|')[2]] || 'orange-8'">
        {{ props.opt.label.split('|')[4] }}
      </q-badge>
    </q-item-label>
    <q-item-label caption>{{ props.opt.label.split('|')[1] }}</q-item-label>
    <q-item-label caption v-if="props.opt.label.split('|')[2] !== 'validada'">{{ props.opt.label.split('|')[2] === 'medida' ? '✓' : '⚠' }} {{ props.opt.label.split('|')[3] }}</q-item-label>
  </q-item-section>
</q-item>'''
SLOT_ELEGIDO_TIPO = r'''<span>{{ props.opt.label.split('|')[0] }}</span>'''


@ui.page('/')
def pagina(pestana: str = '', diseno: str = '', tema: str = '', idioma: str = ''):
    """Página única. Parámetros de la URL (opcionales), p. ej. `/?diseno=mi_yagi&pestana=simulacion`:
    pestana (una de PESTANAS_URL), diseno (nombre en «Mis diseños») y tema ('claro'/'oscuro', sin guardarlo)."""
    # idioma: el de la URL (sin guardarlo), si no el guardado, si no CHIRPTENNA_IDIOMA o el castellano
    i18n.fijar_idioma(i18n.idioma_inicial(idioma or app.storage.general.get('idioma')))
    ui.colors(primary='#b0841a', secondary='#1b1f4d', accent='#e0b84f', positive='#1f9d55')
    ui.input.default_props('outlined dense')
    ui.number.default_props('outlined dense')
    ui.select.default_props('outlined dense options-dense')
    ui.add_css('''
        /* Paleta verde azulada (claro y oscuro). Las variables viven en body para que las usen todas las reglas propias. */
        body.body--light {
            --fondo: #f4f5fb; --tarjeta: #ffffff; --texto: #1b2040; --muted: #5d6385; --linea: #dde0ef;
            --acento: #9a7410; --suave: #fbf1d3; --profundo: #5c4300; --entrada: #fafaff; --chip: #f0cf6b; --chip-texto: #3a2c00;
            --sombra: 0 8px 28px #1b204014; --aviso: #bf360c; --violeta: #5e35b1;
        }
        body.body--dark {
            --fondo: #0e1022; --tarjeta: #171a33; --texto: #e9ebfa; --muted: #a2a8cc; --linea: #2c3157;
            --acento: #e0b84f; --suave: #262a5c; --profundo: #f5de94; --entrada: #12152b; --chip: #e0b84f; --chip-texto: #2b2200;
            --sombra: 0 8px 28px #00000040; --aviso: #ffb74d; --violeta: #c5b3f0;
        }
        body { background: var(--fondo); color: var(--texto);
               font-family: Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
        .nicegui-content { max-width: 1320px; margin: 0 auto; width: 100%; }
        /* Colores propios: los de Quasar (text-grey-8…) van en un @layer con !important y no se pueden
           cambiar para el tema oscuro, así que aquí no se usan. */
        .texto-sec { color: var(--muted); }
        .texto-aviso { color: var(--aviso); }
        .texto-violeta { color: var(--violeta); }
        .ayuda-param { color: var(--muted); cursor: help; }
        /* Cabecera */
        .cabecera { background: linear-gradient(115deg, #1b1f4d 0%, #4f46c8 100%); color: #e9ebfa;
                    padding: 12px 24px; border-bottom: 1px solid #ffffff1a; box-shadow: none; }
        .body--dark .cabecera { background: var(--tarjeta); border-bottom: 1px solid var(--linea); }
        .marca-titulo { font-size: 1.15rem; font-weight: 700; line-height: 1.1; color: #fff; }
        .marca-sub { font-size: .72rem; color: #d4d7ff; opacity: .9; line-height: 1.1; }
        .pildora { border: 1px solid #ffffff40; border-radius: 30px; padding: 3px 10px; font-size: .72rem; color: #e2e4ff; }
        .logo-marca { border-radius: 12px; background: #e9ebfa; padding: 3px; }
        .cabecera .q-field--outlined .q-field__control { background: #ffffff1f; border-radius: 30px; }
        .cabecera .q-field--outlined .q-field__control:before { border-color: #ffffff40; }
        .cabecera .q-field__native, .cabecera .q-field__input, .cabecera .q-select__dropdown-icon { color: #fff; }
        /* Portada de la galería */
        .eyebrow { color: var(--acento); font-size: .72rem; font-weight: 750; letter-spacing: .14em; text-transform: uppercase; }
        .hero-titulo { font-size: 2.3rem; font-weight: 750; line-height: 1.1; letter-spacing: -.02em; color: var(--texto); }
        .hero-sub { color: var(--muted); font-size: .95rem; max-width: 60ch; }
        /* Tarjetas */
        .q-card { background: var(--tarjeta); color: var(--texto); border: 1px solid var(--linea);
                  border-radius: 17px; box-shadow: var(--sombra); }
        .q-card.q-card--flat { box-shadow: var(--sombra); }
        .q-stepper { background: transparent; color: var(--texto); box-shadow: none; border: 1px solid var(--linea); }
        .q-expansion-item { border-radius: 14px; }
        .icono-titulo { background: var(--chip); color: var(--chip-texto); border-radius: 50%; padding: 6px; font-size: 1.15rem; }
        .barra-diseno { border-color: var(--linea); }
        .tarjeta-tipo { transition: box-shadow .15s, transform .15s, border-color .15s; }
        .tarjeta-tipo .q-badge { margin-top: auto; align-self: flex-start; }
        .tarjeta-tipo:hover { border-color: var(--acento); box-shadow: 0 10px 28px #00000026; transform: translateY(-2px); }
        .miniatura svg { width: 200px; height: 110px; display: block; }
        /* Pestañas en píldora */
        .pestanas { color: var(--muted); border-bottom: 1px solid var(--linea); padding-bottom: 6px; }
        .pestanas .q-tabs__content { gap: 4px; }
        .pestanas .q-tab { border-radius: 10px; min-height: 40px; padding: 0 14px; }
        .pestanas .q-tab:hover { background: var(--suave); }
        .pestanas .q-tab--active { color: var(--profundo) !important; background: var(--suave); }
        .pestanas .q-tab--active .q-tab__content, .pestanas .q-tab--active .q-icon { color: var(--profundo) !important; }
        .pestanas .q-tab__indicator, .pestanas .q-focus-helper { display: none; }
        .q-tab__label { font-size: .85rem; font-weight: 600; }
        /* Campos y botones */
        .q-field--outlined { margin-bottom: 4px; }
        .q-field--outlined .q-field__control { border-radius: 9px; background: var(--entrada); min-height: 40px; }
        .q-field--outlined .q-field__control:before { border-color: var(--linea); }
        .q-field--outlined.q-field--focused .q-field__control:after { border-color: var(--acento); }
        .q-field__label { font-size: .82rem; color: var(--muted); }
        .q-field__native, .q-field__input, .q-select__dropdown-icon { color: var(--texto); }
        .q-btn { border-radius: 9px; font-weight: 600; }
        .q-btn--outline { border-color: var(--linea); color: var(--acento); }
        .body--dark .q-btn--outline:hover { background: var(--suave); }
        .q-badge { border-radius: 30px; }
        .q-table tbody td { color: var(--texto); }
        .q-separator { background: var(--linea); }
        .q-menu { background: var(--tarjeta); color: var(--texto); border: 1px solid var(--linea); border-radius: 12px; }
        .q-item__label--caption { color: var(--muted); }
        @media (max-width: 600px) {
            .hero-titulo { font-size: 1.7rem; }
            .cabecera { padding: 10px 12px; }
        }
    ''')
    # ================================================================== cabecera
    # Easter egg: 5 pinchazos seguidos en el grillo pasan al «idioma LoRa» (y otros 5 lo quitan)
    clics_logo = {'n': 0, 't': 0.0}

    def clic_logo():
        ahora = time.time()
        clics_logo['n'] = clics_logo['n'] + 1 if ahora - clics_logo['t'] < 1.5 else 1
        clics_logo['t'] = ahora
        if clics_logo['n'] >= 5:
            clics_logo['n'] = 0
            app.storage.general['idioma'] = i18n.IDIOMA_BASE if i18n.idioma() == i18n.IDIOMA_LORA else i18n.IDIOMA_LORA
            ui.navigate.to('/')

    with ui.header().props('flat').classes('cabecera items-center gap-3'):
        if os.path.exists(LOGO):
            ui.image(LOGO).classes('w-11 h-11 logo-marca cursor-pointer').on('click', clic_logo)
        with ui.column().classes('gap-0'):
            ui.label(tr('Chirptenna')).classes('marca-titulo')
            ui.label(tr('antenas impresas para PCB')).classes('marca-sub gt-xs')
        ui.label(f'v{__version__}').classes('pildora gt-xs') \
            .tooltip(tr('Alpha: casi todo validado solo en simulación. Mide siempre la antena fabricada.'))
        ui.space()
        sel_idioma = ui.select(i18n.idiomas(), value=i18n.idioma()).props('dense borderless options-dense dark') \
            .classes('text-caption w-28').tooltip(tr('Idioma de la interfaz'))
        lbl_diseno = ui.label().classes('pildora')
        lbl_resumen = ui.label().classes('marca-sub gt-sm')
        btn_tema = ui.button().props('flat round dense color=white')

    # ================================================================== tema claro / oscuro
    # 'auto' sigue al sistema; la preferencia se guarda en app.storage.general (.nicegui/ en la raíz)
    modo_oscuro = ui.dark_mode()
    tema_url = {'claro': 'claro', 'oscuro': 'oscuro'}.get(tema)
    tema = {'modo': tema_url or app.storage.general.get('tema', 'auto'), 'oscuro': False}
    if tema['modo'] != 'auto':              # modo fijo: se aplica ya, antes de dibujar nada
        tema['oscuro'] = tema['modo'] == 'oscuro'
        modo_oscuro.value = tema['oscuro']
    ICONOS_TEMA = {'auto': ('brightness_auto', tr('Tema: automático (como el sistema)')),
                   'claro': ('light_mode', tr('Tema: claro')), 'oscuro': ('dark_mode', tr('Tema: oscuro'))}

    def T(fig):
        """Adapta una figura de Plotly al tema actual (se llama en cada ui.plotly / update_figure)."""
        if not tema['oscuro']:
            return fig
        fondo, rejilla, texto = '#12152b', '#2c3157', '#e9ebfa'
        fig.update_layout(template='plotly_dark', paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor=fondo,
                          font_color=texto)
        fig.update_xaxes(gridcolor=rejilla, zerolinecolor='#555')
        fig.update_yaxes(gridcolor=rejilla, zerolinecolor='#555')
        if fig.layout.polar is not None:
            fig.update_polars(bgcolor=fondo, radialaxis_gridcolor=rejilla, angularaxis_gridcolor=rejilla)
        for traza in fig.data:
            linea = getattr(traza, 'line', None)
            if linea is not None and linea.color in ('#444', 'black', '#999', '#ddd'):
                traza.line.color = {'#999': '#777', '#ddd': '#3f4449'}.get(linea.color, '#cfd8dc')
            if getattr(traza, 'mode', None) == 'text':
                traza.textfont.color = texto
        for sh in fig.layout.shapes or ():
            if sh.line is not None and sh.line.color == '#444':
                sh.line.color = '#cfd8dc'
        return fig

    async def aplicar_tema(repintar=True):
        modo = tema['modo']
        if modo == 'auto':
            modo_oscuro.value = None
            try:
                await ui.context.client.connected()
                oscuro = bool(await ui.run_javascript(
                    "window.matchMedia('(prefers-color-scheme: dark)').matches", timeout=3))
            except Exception:
                oscuro = False
        else:
            oscuro = modo == 'oscuro'
            modo_oscuro.value = oscuro
        icono, ayuda = ICONOS_TEMA[modo]
        btn_tema.props(f'icon={icono}')
        btn_tema.tooltip(ayuda)
        cambia = oscuro != tema['oscuro']
        tema['oscuro'] = oscuro
        if repintar and cambia:
            repintar_graficas()

    async def cambiar_tema():
        orden = ['auto', 'claro', 'oscuro']
        tema['modo'] = orden[(orden.index(tema['modo']) + 1) % 3]
        app.storage.general['tema'] = tema['modo']
        await aplicar_tema()
        ui.notify(ICONOS_TEMA[tema['modo']][1])

    btn_tema.on_click(cambiar_tema)

    def cambiar_idioma(e):
        if e.value == i18n.idioma():
            return
        app.storage.general['idioma'] = e.value
        ui.navigate.to('/')            # la página se reconstruye entera con el idioma nuevo (y sin parámetros de URL)

    sel_idioma.on_value_change(cambiar_idioma)

    # ================================================================== barra del diseño (siempre visible)
    with ui.card().classes('w-full barra-diseno q-pa-sm').props('flat bordered'):
        with ui.row().classes('w-full items-end wrap gap-x-3 gap-y-1'):
            nombre_in = ui.input(tr('Nombre del diseño'), value='antena').classes('w-48')
            sel_tipo = ui.select({k: _etiqueta_tipo(k) for k in _orden_galeria()}, value=estado['clave'],
                                 label=tr('Tipo de antena')).classes('w-80')
            sel_tipo.add_slot('option', SLOT_OPCION_TIPO)
            sel_tipo.add_slot('selected-item', SLOT_ELEGIDO_TIPO)
            with ui.column().classes('gap-0'):
                ui.label(tr('Banda de uso')).classes('text-caption texto-sec')
                banda = ui.select({k: tr(k) for k in BANDAS}, value='2,4 GHz').props('dense outlined options-dense').classes('w-48')
            f_in = ui.number(tr('Centro [MHz]'), value=estado['f_MHz'], min=100, max=10000, step=0.005,
                             format='%.3f').classes('w-32')
            bw_in = ui.number(tr('Ancho [MHz]'), value=estado['bw_MHz'], min=0.05, max=5000, step=0.05,
                              format='%.2f').classes('w-28')
            rango = ui.label().classes('text-caption texto-sec self-center')
            ui.space()
            btn_guardar = ui.button(tr('Guardar diseño'), icon='save').props('color=primary no-caps')
        desc = ui.label().classes('text-caption texto-sec')
        cont_problemas = ui.column().classes('w-full gap-0')

    # ================================================================== pestañas
    with ui.tabs().classes('w-full pestanas').props('align=left inline-label no-caps') as pestanas:
        t_gal = ui.tab(tr('Elegir antena'), icon='apps')
        t_diseno = ui.tab(tr('Diseño'), icon='architecture')
        t_sim = ui.tab(tr('Simulación'), icon='insights')
        t_fab = ui.tab(tr('Fabricar'), icon='precision_manufacturing')
        t_medir = ui.tab(tr('Medir'), icon='settings_input_antenna')
        t_bib = ui.tab(tr('Mis diseños'), icon='folder_special')

    with ui.tab_panels(pestanas, value=t_gal).classes('w-full bg-transparent'):
        # -------------------------------------------------------------- 0. Galería de tipos
        with ui.tab_panel(t_gal).classes('q-pa-sm'):
            with ui.row().classes('w-full items-end gap-2 q-pt-md'):
                with ui.column().classes('gap-1'):
                    ui.label(tr('Antenas impresas para PCB')).classes('eyebrow')
                    ui.label(tr('Diseña la antena de tu placa.')).classes('hero-titulo')
                    ui.label(tr('Elige el tipo, ajústalo a tu banda, simula y descarga los archivos listos para fabricar.')).classes('hero-sub')
                ui.space()
                ui.button(tr('Ponerla en mi placa (Gerber)'), icon='developer_board',
                          on_click=lambda: ui.navigate.to(f'/integrar/?idioma={i18n.idioma()}')).props('unelevated no-caps') \
                    .tooltip(tr('Sube los Gerber de una placa ya hecha, marca el pin de RF y el programa pone la antena, traza la línea de 50 Ω, avisa de lo que puede dar problemas y lo simula.'))
                ui.button(tr('Abrir un diseño guardado'), icon='folder_open',
                          on_click=lambda: pestanas.set_value(t_bib)).props('outline no-caps')
            ui.label(tr('Elige el tipo de antena')).classes('text-subtitle1 text-weight-bold q-mt-md')
            ui.label(tr('Al elegirla se dimensiona para la banda de la barra de arriba. Solo verás los parámetros '
                     'básicos; el resto está en «Ajustes avanzados». Casi todo está validado solo en simulación.')
                     ).classes('text-caption texto-sec')
            for g_clave, g_titulo, g_desc in guia.GRUPOS:
                claves = [k for k in _orden_galeria() if guia.info_tipo(k)[0] == g_clave]
                if not claves:
                    continue
                if g_clave == 'experimental':
                    # plegado: un usuario nuevo no debe ver primero lo que no funciona o está sin validar
                    marco = ui.expansion(tr(g_titulo), caption=tr(g_desc), icon='science').classes('w-full q-mt-md')
                else:
                    marco = contextlib.nullcontext()
                    ui.label(tr(g_titulo)).classes('text-subtitle1 text-weight-medium q-mt-md')
                    ui.label(tr(g_desc)).classes('text-caption texto-sec')
                with marco, ui.row().classes('w-full wrap gap-3 items-stretch'):
                    for k in claves:
                        est, comentario = problemas.estado(k)
                        with ui.card().classes('w-60 cursor-pointer tarjeta-tipo q-pa-sm') \
                                .on('click', lambda k=k: elegir_tipo(k)):
                            ui.html(_miniatura(k), sanitize=False).classes('miniatura self-center')
                            ui.label(tr(tipos.CATALOGO[k].nombre).split(' (')[0]).classes('text-weight-medium')
                            ui.label(tr(guia.info_tipo(k)[1])).classes('text-caption')
                            ui.badge(tr(problemas.ESTADO_TEXTO[est]), color=COLOR_ESTADO[est]) \
                                .props('outline' if est == 'validada' else '').tooltip(tr(comentario))

        # -------------------------------------------------------------- 1. Diseño
        with ui.tab_panel(t_diseno).classes('q-pa-sm'):
            with ui.row().classes('w-full wrap items-start gap-4'):
                with ui.column().classes('w-full sm:w-[380px] gap-2'):
                    with ui.card().classes('w-full'):
                        _titulo_card(tr('Tamaño y material'), 'straighten')
                        sel_sus = ui.select({**{k: tr(k) for k in SUSTRATOS}, materiales.PERSONALIZADO: tr('Personalizado…')},
                                            value=_opcion_sustrato(estado['sustrato']), label=tr('Sustrato')).classes('w-full')
                        # material propio (un PTFE o un Rogers que no está en la lista): los tres valores del laminador
                        fila_pers = ui.column().classes('w-full gap-1')
                        with fila_pers:
                            with ui.row().classes('w-full no-wrap gap-2'):
                                num_er = ui.number(tr('εr'), value=_pers_inicial(estado['sustrato'], 0, 2.65), min=1.0, max=20.0, step=0.01,
                                                   format='%.3g').classes('grow')
                                num_tand = ui.number(tr('tanδ'), value=_pers_inicial(estado['sustrato'], 1, 0.0019), min=0.0, max=0.2, step=0.0001,
                                                     format='%.4g').classes('grow')
                                num_h = ui.number(tr('Grosor [mm]'), value=_pers_inicial(estado['sustrato'], 2, 1.65), min=0.02, max=6.0, step=0.01,
                                                  format='%.3g').classes('grow')
                            ui.label(tr('Pon εr y tanδ que da el fabricante a la frecuencia de uso. Sin medir un cupón, la frecuencia real puede '
                                        'desviarse un par de por ciento; con PTFE las pistas salen más anchas.')
                                     ).classes('text-caption texto-sec')
                        fila_pers.set_visibility(sel_sus.value == materiales.PERSONALIZADO)
                        btn_ajustar = ui.button(tr('Ajustar tamaño a la frecuencia'), icon='tune') \
                            .props('color=primary no-caps').classes('w-full')
                        btn_bw = ui.button(tr('Ampliar ancho de banda'), icon='open_in_full') \
                            .props('outline color=primary no-caps').classes('w-full')
                        aviso_ajuste = ui.label().classes('text-caption text-orange-9')
                    with ui.card().classes('w-full'):
                        _titulo_card(tr('Parámetros'), 'tune')
                        cont_params = ui.column().classes('w-full gap-0')
                    with ui.card().classes('w-full'):
                        _titulo_card(tr('Carcasa 3D'), 'view_in_ar')
                        ui.label(tr('Material, pared y cierre de la carcasa que se imprime (STL en Fabricar) y que se puede poner en la simulación. '
                                    'Elige «Carcasa» en la vista 3D para verla montada, abierta o explosionada con la placa.')).classes('text-caption texto-sec')
                        car_ctl = {}
                        car_ctl['material'] = ui.select({**{k: tr(v) for k, v in carcasa.DESCRIPCIONES.items()}, carcasa.PERSONALIZADO: tr('Personalizado (εr y tanδ propias)')},
                                                        value=estado['carcasa']['material'],
                                                        label=tr('Material de impresión')).classes('w-full').tooltip(
                            tr('Valores típicos de hoja técnica a ~2,4 GHz, sin medir: el color, la marca y la humedad los mueven. Mide el tuyo con el cupón C. Nada de fibra de carbono (CF), grafito ni filamentos conductores o ESD: son conductores y apantallan la antena.'))
                        car_ctl['relleno'] = ui.number(tr('Relleno (%)'), value=estado['carcasa']['relleno'], step=5, format='%.0f', min=carcasa.LIMITES['relleno'][0], max=carcasa.LIMITES['relleno'][1]).classes('w-full').tooltip(
                            tr('Una pared de 1,6 mm suele ser maciza (100 %). Con menos relleno la εr efectiva baja. No cuenta con el material Personalizado: se supone medido ya con tu relleno.'))
                        aviso_material = ui.label(tr('Valores GENÉRICOS de hoja técnica y de la literatura, sin medir: cada filamento (marca, color, humedad, fibra de vidrio) es distinto. Mide el tuyo con el cupón C y úsalo como «Personalizado» antes de fiarte de una simulación con carcasa.')).classes('text-caption texto-aviso')
                        prop_material = ui.label().classes('text-caption texto-sec')
                        with ui.row().classes('w-full no-wrap gap-2') as fila_material:
                            car_ctl['er'] = ui.number(tr('εr del plástico'), value=estado['carcasa']['er'], step=0.05, format='%.2f',
                                                      min=carcasa.LIMITES['er'][0], max=carcasa.LIMITES['er'][1]).classes('grow')
                            car_ctl['tand'] = ui.number(tr('tanδ del plástico'), value=estado['carcasa']['tand'], step=0.001, format='%.4f',
                                                        min=carcasa.LIMITES['tand'][0], max=carcasa.LIMITES['tand'][1]).classes('grow')
                        fila_material.set_visibility(estado['carcasa']['material'] == carcasa.PERSONALIZADO)
                        car_ctl['relleno'].set_visibility(estado['carcasa']['material'] != carcasa.PERSONALIZADO)
                        with ui.row().classes('w-full no-wrap gap-2'):
                            for k_c, txt_c in (('pared', tr('Pared (mm)')), ('holgura', tr('Holgura lateral (mm)'))):
                                car_ctl[k_c] = ui.number(txt_c, value=estado['carcasa'][k_c], step=0.1, format='%.1f',
                                                         min=carcasa.LIMITES[k_c][0], max=carcasa.LIMITES[k_c][1]).classes('grow')
                        with ui.row().classes('w-full no-wrap gap-2'):
                            for k_c, txt_c in (('espacio_abajo', tr('Aire bajo la placa (mm)')), ('espacio_arriba', tr('Aire sobre la placa (mm)'))):
                                car_ctl[k_c] = ui.number(txt_c, value=estado['carcasa'][k_c], step=0.5, format='%.1f',
                                                         min=carcasa.LIMITES[k_c][0], max=carcasa.LIMITES[k_c][1]).classes('grow')
                        car_ctl['radio'] = ui.number(tr('Radio de las esquinas (mm)'), value=estado['carcasa']['radio'], step=0.5, format='%.1f',
                                                     min=carcasa.LIMITES['radio'][0], max=carcasa.LIMITES['radio'][1]).classes('w-full')
                        car_ctl['fijacion'] = ui.select({k: tr(v) for k, v in carcasa.FIJACIONES.items()}, value=estado['carcasa']['fijacion'],
                                                        label=tr('Cierre de la carcasa')).classes('w-full').tooltip(
                            tr('Con tornillo hay cuatro orejetas en las esquinas, con un tornillo de metal junto a la placa: la simulación lo incluye (cabeza, caña, '
                               'tuerca o inserto) y dice cuánto mueve la frecuencia. Pegada no lleva metal.'))
                        car_ctl['tornillo'] = ui.select(list(carcasa.TORNILLOS), value=estado['carcasa']['tornillo'],
                                                        label=tr('Tornillo')).classes('w-full')
                        car_ctl['abertura'] = ui.checkbox(tr('Abertura para el conector'), value=bool(estado['carcasa']['abertura']))
                with ui.column().classes('grow basis-[320px] min-w-0 gap-2'):
                    with ui.card().classes('w-full'):
                        with ui.row().classes('w-full items-center gap-3'):
                            tog_vista = ui.toggle({'2d': '2D', '3d': '3D', 'carcasa': tr('Carcasa')}, value='2d').props('dense no-caps')
                            tog_vcar = ui.toggle({k: tr(v) for k, v in vista_carcasa.MODOS.items()}, value='montada').props('dense no-caps')
                            tog_vcar.tooltip(tr('Montada: carcasa cerrada con la placa dentro. Abierta: la base con la placa puesta y sin tapa. '
                                                'Explosionada: base, placa y tapa separadas, con los tornillos.'))
                            tog_vcar.set_visibility(False)
                            chk_expl = ui.checkbox(tr('Explosionada'), value=False).tooltip(
                                tr('Dibuja cada placa a fabricar por separado, en orden y con su cantidad (solo en antenas modulares).'))
                            chk_expl.set_visibility(False)
                        grafico = ui.plotly({}).classes('w-full h-[560px]')
                    with ui.row().classes('w-full wrap items-start gap-2'):
                        with ui.card().classes('grow basis-[280px]'):
                            _titulo_card(tr('Resultado (estimación)'), 'analytics')
                            tabla_info = ui.column().classes('w-full gap-0')
                        with ui.card().classes('grow basis-[280px]'):
                            _titulo_card(tr('Consejos'), 'lightbulb')
                            lista_consejos = ui.column().classes('w-full gap-1')

        # -------------------------------------------------------------- 2. Simulación
        with ui.tab_panel(t_sim).classes('q-pa-sm'):
            with ui.card().classes('w-full'):
                _titulo_card(tr('Simulación'), 'insights')
                with ui.row().classes('w-full items-center wrap gap-2'):
                    matlab_ok, matlab_motivo = simular_matlab.disponible()
                    sel_motor = ui.select({'openems': 'openEMS', 'matlab': tr('MATLAB (Antenna Toolbox)'), 'ambos': tr('openEMS + MATLAB')},
                                          value='openems', label=tr('Motor')).classes('w-52')
                    if matlab_ok:
                        # la ayuda va en un icono aparte: como tooltip del selector tapaba las opciones del menú desplegable
                        ui.icon('help_outline', size='sm').classes('texto-sec cursor-help').tooltip(
                            tr('openEMS: el motor del proyecto (FDTD, con ajuste y GPU). MATLAB: método de momentos de la Antenna '
                               'Toolbox, más aproximado, sin ajuste ni eficiencia; solo placas sencillas con alimentación en el borde. '
                               'Ambos: simula con openEMS y luego con MATLAB la antena ajustada, y superpone los dos S11.'))
                    else:
                        sel_motor.props('disable')
                        sel_motor.tooltip(tr('MATLAB no disponible: {0}.', matlab_motivo))
                    sel_prec = ui.select(list(PRECISIONES), value='normal', label=tr('Precisión')).classes('w-32')
                    chk_ajustar = ui.checkbox(tr('Ajustar a la frecuencia simulando'), value=True)
                    gpu_ok, gpu_motivo = gpu.disponible()
                    chk_malla = ui.checkbox(tr('Verificar con otra malla'), value=False).tooltip(
                        tr('Repite la simulación con el paso de malla un 15 % menor y un 15 % mayor y avisa si el resultado '
                           'cambia mucho (tarda el triple). Se hace siempre con dos bandas, paneles y arrays.'))
                    chk_tol = ui.checkbox(tr('Analizar tolerancias'), value=False).tooltip(
                        tr('Simula la antena con la εr dentro de su tolerancia (±5 % en FR4, ±1,5 % en los PTFE de JLC), el grosor un ±10 % y el cobre ±0,05 mm (6 simulaciones más) y dice si la banda '
                           'sigue cubierta con esas tolerancias de fabricación.'))
                    sel_entorno = ui.select({k: tr(v) for k, v in entorno.PREDEFINIDOS.items()}, value=[], multiple=True, clearable=True,
                                            label=tr('Entorno')).classes('w-64').tooltip(
                        tr('Simula además con una carcasa de ABS, una batería metálica o una mano cerca y dice cuánto cambian la frecuencia y la '
                           'eficiencia (2 simulaciones más).'))
                    chk_carcasa = ui.checkbox(tr('Ajustar y simular con la carcasa del diseño'),
                                              value=bool(estado['carcasa'].get('simular'))).tooltip(
                        tr('Pone la carcasa de la pestaña Diseño (material, pared, holguras) alrededor de la placa y centra la antena con ella '
                           'puesta. Dice además cuánto habría resonado sin la carcasa (2 simulaciones más). No vale con MATLAB, módulos ni reflector.'))
                    chk_carcasa.on_value_change(lambda e: (estado['carcasa'].__setitem__('simular', bool(e.value)), marcar_cambio()))
                    chk_gpu = ui.checkbox(tr('Aceleración por GPU (experimental)'), value=gpu_ok)
                    if gpu_ok:
                        chk_gpu.tooltip(tr('Usa el openEMS compilado con motor GPU: en las pruebas, ~10× más rápido. '
                                           'Si falla, usa la CPU.'))
                    else:
                        chk_gpu.props('disable')
                        chk_gpu.tooltip(tr('No disponible: {0}. Hay que compilar openEMS con GPU (ver RETOMAR.md).',
                                           gpu_motivo))
                    btn_sim = ui.button(tr('Simular'), icon='play_arrow').props('color=deep-purple no-caps')

                    def cambiar_motor():
                        """Con solo MATLAB no hay precisión, ajuste, verificación de malla, tolerancias, entorno ni GPU."""
                        solo_matlab = sel_motor.value == 'matlab'
                        for c in (sel_prec, chk_ajustar, chk_malla, chk_tol, sel_entorno, chk_carcasa):
                            c.set_enabled(not solo_matlab)
                        if gpu_ok:
                            chk_gpu.set_enabled(not solo_matlab)
                    sel_motor.on_value_change(lambda _: cambiar_motor())
                ui.label(tr('Rápida: para tantear (±3 %). Normal: diseño. Fina: comprobación final (más lenta). '
                         'Cada simulación tarda de 1 a 15 min según el tamaño; el ajuste hace 2–5. '
                         'Si el diseño está guardado, el resultado se guarda con él.')
                         ).classes('text-caption texto-sec')
                with ui.row().classes('w-full items-center gap-2'):
                    car_ctl_resumen_sim = ui.label().classes('text-caption text-weight-medium')
                    ui.button(tr('Cambiar la carcasa'), icon='edit', on_click=lambda: setattr(pestanas, 'value', t_diseno)) \
                        .props('flat dense no-caps color=teal')
                registro = ui.log(max_lines=200).classes('w-full h-32 text-caption')
            res_sim = ui.column().classes('w-full gap-2 q-mt-sm')

        # -------------------------------------------------------------- 3. Fabricar
        with ui.tab_panel(t_fab).classes('q-pa-sm'):
            with ui.row().classes('w-full wrap items-start gap-4'):
                with ui.card().classes('grow basis-[340px]'):
                    _titulo_card(tr('Comprobaciones de fabricación'), 'rule')
                    sel_reg = ui.select({k: tr(k) for k in fabricacion.REGLAS}, value=estado['reglas'],
                                        label=tr('Reglas del fabricante')).classes('w-full')
                    lista_drc = ui.column().classes('w-full gap-1 q-mt-sm')
                with ui.card().classes('grow basis-[340px]'):
                    _titulo_card(tr('Exportar'), 'download')
                    ui.label(tr('Guarda el diseño y exporta la placa de prueba KiCad, la huella, los Gerber para JLC '
                             '(con taladros) y el DXF en la carpeta «fabricacion» del diseño. Pasa el DRC de KiCad.')
                             ).classes('text-caption texto-sec')
                    btn_export = ui.button(tr('Exportar KiCad + Gerber + DXF'), icon='download') \
                        .props('color=positive no-caps').classes('w-full q-mt-sm')
                    btn_informe = ui.button(tr('Informe en PDF'), icon='picture_as_pdf').props('outline no-caps').classes('w-full q-mt-xs')
                    ui.label(tr('Geometría, parámetros, consejos y, si el diseño tiene simulación guardada, S11, ROE, Smith, diagrama, '
                                'tolerancias y red de adaptación.')).classes('text-caption texto-sec')
                    res_export = ui.column().classes('w-full gap-1')
                with ui.card().classes('grow basis-[340px]'):
                    _titulo_card(tr('Serigrafía (inscripciones)'), 'format_paint')
                    ui.label(tr('Van en la cara de abajo, espejadas para leerse al darle la vuelta, donde no estorban: '
                             'sobre la masa o lejos de la antena. Si no cabe todo, se mantienen el logo y la primera '
                             'línea y se quitan las últimas. Las marcas de corte, «vivo»/«malla» y las referencias de '
                             'los componentes se ponen siempre.')).classes('text-caption texto-sec')
                    sel_logo = ui.select({k: tr(v) for k, v in LOGO_OPCIONES.items()}, value=estado['serigrafia'].get('logo', 'grande'),
                                         label=tr('Logo de Chirptenna')).classes('w-full')
                    aviso_logo = ui.label(tr(AVISO_SIN_LOGO)).classes('text-caption texto-violeta')
                    aviso_logo.set_visibility(estado['serigrafia'].get('logo') == 'ninguno')
                    chk_seri = {}
                    for clave_s, texto_s in SERIGRAFIA_OPCIONES:
                        chk_seri[clave_s] = ui.checkbox(tr(texto_s), value=bool(estado['serigrafia'].get(clave_s)))
                    seri_libre = ui.textarea(tr('Texto libre (una línea por renglón)'),
                                             value=estado['serigrafia'].get('libre', '')) \
                        .classes('w-full').props('autogrow dense')
                    ui.label(tr('Así quedará el texto:')).classes('text-caption texto-sec q-mt-sm')
                    seri_vista = ui.column().classes('w-full gap-0 q-pa-xs').style(
                        'font-family: monospace; border: 1px dashed #8a9aa3; border-radius: 4px')
                with ui.card().classes('grow basis-[340px]'):
                    _titulo_card(tr('Carcasa 3D (STL)'), 'view_in_ar')
                    ui.label(tr('Base y tapa para imprimir en 3D, a la medida de la placa: reborde de apoyo, labio de encaje, '
                                'cierre con tornillo (autorroscante, con tuerca o con inserto) o pegado, y abertura para el conector. La tapa sale boca abajo, lista para imprimir. '
                                'En Simulación puedes ajustar y simular la antena con la carcasa puesta.')).classes('text-caption texto-sec')
                    car_ctl_resumen = ui.label().classes('text-caption text-weight-medium')
                    ui.label(tr('El material, la pared y el cierre se definen en Diseño (tarjeta «Carcasa 3D»), donde también se ve la carcasa en 3D.')).classes('text-caption texto-sec')
                    btn_stl = ui.button(tr('Generar STL (base y tapa)'), icon='view_in_ar').props('color=positive no-caps').classes('w-full q-mt-sm')
                    res_carcasa = ui.column().classes('w-full gap-1')
                    ui.button(tr('Medir mi plástico (asistente)'), icon='science', on_click=lambda: ir_asistente_materiales()) \
                        .props('flat dense no-caps color=teal').classes('w-full q-mt-sm').tooltip(
                        tr('El asistente de la pestaña Medir te guía para medir la εr y la tanδ de tu plástico con el cupón C y las lleva aquí.'))
        # -------------------------------------------------------------- 4. Medir
        with ui.tab_panel(t_medir).classes('q-pa-sm'):
            with ui.row().classes('w-full wrap items-start gap-4'):
                with ui.card().classes('w-full sm:w-[420px] q-pa-none'):
                    with ui.row().classes('items-center q-px-md q-pt-sm'):
                        _titulo_card(tr('Asistente del NanoVNA'), 'settings_input_antenna')
                    with ui.row().classes('items-center q-px-md gap-1'):
                        ui.button(tr('Abrir Chirptenna VNA'), icon='open_in_new', on_click=lambda: abrir_vna_web()) \
                            .props('flat dense no-caps color=teal').tooltip(
                                tr('La web Chirptenna VNA mide con Web Serial. Cierra aquí la conexión al NanoVNA antes: '
                                   'solo una de las dos puede tener el puerto.'))
                        ui.button(tr('.s1p simulado'), icon='download', on_click=lambda: bajar_s1p_simulado()) \
                            .props('flat dense no-caps color=teal').tooltip(
                                tr('S11 de la última simulación en Touchstone, para cargarlo como referencia en Chirptenna VNA'))
                    with ui.stepper().props('vertical flat header-nav').classes('w-full') as pasos_vna:
                        # ---- 1. conectar
                        with ui.step(tr('Conectar el NanoVNA'), icon='usb'):
                            ui.label(tr('Conéctalo por USB. Solo se lee su estado: su calibración y sus slots '
                                     'guardados no se tocan.')).classes('text-caption texto-sec')
                            info_vna = ui.label().classes('text-caption')
                            with ui.stepper_navigation():
                                btn_conectar = ui.button(tr('Buscar el NanoVNA'), icon='search').props('color=teal no-caps')
                                ui.button(tr('Saltar (subir un .s1p)'), on_click=lambda: pasos_vna.set_value('Medir y ajustar')
                                          ).props('flat no-caps')
                        # ---- 2. calibrar
                        with ui.step(tr('Calibración'), icon='tune'):
                            ui.label(tr('Calibra al final del latiguillo que vayas a usar con la antena: el plano de '
                                     'medida queda ahí.')).classes('text-caption texto-sec')
                            modo_cal = ui.toggle({0: tr('Usar una guardada'), 1: tr('Calibrar ahora')}, value=0) \
                                .props('dense no-caps')
                            cont_cal_guardada = ui.column().classes('w-full gap-1')
                            with cont_cal_guardada:
                                calibs = []
                                try:
                                    import calibracion as _cal
                                    calibs = _cal.listar()
                                except Exception:
                                    pass
                                sel_cal = ui.select(calibs, value=(calibs[-1] if calibs else None),
                                                    label=tr('Calibración del PC')).classes('w-full')
                                info_cal = ui.label().classes('text-caption')
                            cont_cal_nueva = ui.column().classes('w-full gap-1')
                            with cont_cal_nueva:
                                with ui.row().classes('w-full no-wrap gap-2'):
                                    cal_ini = ui.number(tr('Desde [MHz]'), format='%.1f', min=0.05, max=6000).classes('grow')
                                    cal_fin = ui.number(tr('Hasta [MHz]'), format='%.1f', min=0.05, max=6000).classes('grow')
                                    cal_pts = ui.number(tr('Puntos'), value=301, min=11, max=2020, step=1, format='%.0f'
                                                        ).classes('w-20')
                                cal_nombre = ui.input(tr('Nombre de la calibración')).classes('w-full')
                                btn_cal_empezar = ui.button(tr('Empezar'), icon='play_arrow').props('outline color=teal no-caps')
                                filas_cal = ui.column().classes('w-full gap-1')
                                btn_cal_guardar = ui.button(tr('Guardar calibración'), icon='save') \
                                    .props('color=teal no-caps').classes('w-full')
                                res_cal = ui.label().classes('text-caption')
                            with ui.stepper_navigation():
                                ui.button(tr('Siguiente'), on_click=lambda: pasos_vna.next()).props('color=teal no-caps')
                                ui.button(tr('Atrás'), on_click=lambda: pasos_vna.previous()).props('flat no-caps')
                        # ---- 3. comprobar
                        with ui.step(tr('Comprobar la calibración'), icon='fact_check'):
                            ui.label(tr('Pon la CARGA de 50 Ω al final del latiguillo. Bien calibrado, |S11| queda '
                                     'por debajo de −30 dB.')).classes('text-caption texto-sec')
                            res_verif = ui.label().classes('text-caption')
                            with ui.stepper_navigation():
                                btn_verif = ui.button(tr('Comprobar'), icon='fact_check').props('color=teal no-caps')
                                ui.button(tr('Siguiente'), on_click=lambda: pasos_vna.next()).props('flat no-caps')
                                ui.button(tr('Atrás'), on_click=lambda: pasos_vna.previous()).props('flat no-caps')
                        # ---- 4. medir y ajustar
                        with ui.step(tr('Medir y ajustar'), icon='straighten'):
                            ui.label(tr('Conecta la antena. Cada medida se guarda en el diseño con su etiqueta; el modo '
                                     'en vivo repite la medida cerca de la banda mientras cortas o cambias la red '
                                     'en π, sin guardarla.')).classes('text-caption texto-sec')
                            etiqueta_in = ui.input(tr('Etiqueta'), placeholder='p. ej. sin cortar, tras la marca 2') \
                                .classes('w-full')
                            notas_medida = ui.input(tr('Notas (opcional)')).classes('w-full')
                            with ui.row().classes('w-full items-center gap-2'):
                                btn_medir = ui.button(tr('Medir y guardar'), icon='add_chart').props('color=teal no-caps')
                                sw_vivo = ui.switch(tr('En vivo'))
                            vivo_txt = ui.label().classes('text-caption text-weight-medium')
                            vivo_graf = ui.plotly({}).classes('w-full h-[220px]')
                            vivo_graf.set_visibility(False)
                            btn_guardar_vivo = ui.button(tr('Guardar esta medida'), icon='save') \
                                .props('outline color=teal no-caps')
                            btn_guardar_vivo.set_visibility(False)
                            ui.separator().classes('q-my-sm')
                            subida = ui.upload(label=tr('…o sube un .s1p'), auto_upload=True, max_files=1) \
                                .props('accept=.s1p,.S1P flat bordered').classes('w-full')
                            with ui.stepper_navigation():
                                ui.button(tr('Atrás'), on_click=lambda: pasos_vna.previous()).props('flat no-caps')
                with ui.column().classes('grow basis-[340px] min-w-0 gap-2'):
                    with ui.card().classes('w-full'):
                        _titulo_card(tr('Simulado frente a medido'), 'stacked_line_chart')
                        lista_medidas = ui.column().classes('w-full gap-0')
                        cont_comparacion = ui.column().classes('w-full')
                    with ui.card().classes('w-full'):
                        _titulo_card(tr('Asistente de ajuste'), 'build')
                        ui.label(tr('A partir de una medida te dice qué marca cortar, cuántos puentes cerrar o qué '
                                 'poner en la red en π. Pulsa «Analizar» en una medida.')
                                 ).classes('text-caption texto-sec')
                        res_asist = ui.column().classes('w-full gap-1')
                    with ui.card().classes('w-full') as tarjeta_materiales:
                        _titulo_card(tr('Asistente de materiales (cupón C)'), 'science')
                        ui.label(tr('Mide la εr del FR4 de tu cupón o la εr (y, aproximada, la tanδ) de un plástico (la carcasa, un radomo) con los stubs abiertos del cupón C. '
                                    'Solo necesita S11: lo mide cualquier NanoVNA, también los normales de 900 MHz. Sube el .s1p (el del asistente del NanoVNA de arriba o de Chirptenna VNA) o escribe los valores.')).classes('text-caption texto-sec')
                        with ui.stepper().props('vertical flat header-nav').classes('w-full') as pasos_mat:
                            with ui.step(tr('Qué medir'), icon='help_outline'):
                                mat_modo = ui.toggle({'plastico': tr('Un plástico'), 'fr4': tr('El FR4 del cupón')}, value='plastico').props('dense no-caps')
                                mat_stub = ui.select({k: tr('Stub de {0:g} mm: λ/4 a unos {1:g} MHz', plastico.STUBS[k]['L'], round(plastico.REF_STUBS[k][0], -1)) for k in plastico.STUBS},
                                                     value='S43', label=tr('Stub')).classes('w-full')
                                mat_n = ui.select({1: tr('Modo 1: λ/4 (el más bajo)'), 2: tr('Modo 2: 3λ/4 (3× la frecuencia)'), 3: tr('Modo 3: 5λ/4 (5× la frecuencia)')},
                                                  value=1, label=tr('Resonancia')).classes('w-full')
                                mat_esperada = ui.label().classes('text-caption texto-sec')
                                mat_aviso = ui.label().classes('text-caption texto-aviso')
                                with ui.stepper_navigation():
                                    ui.button(tr('Siguiente'), on_click=lambda: pasos_mat.next()).props('color=teal no-caps')
                            with ui.step(tr('Preparar'), icon='construction'):
                                ui.label(tr('1. Pide a JLC el cupón C (python cupon/generar_cupon.py C → cupon/cupon_C/cupon_C_JLC.zip). '
                                            '2. Calibra el NanoVNA (OSL) al final del latiguillo, en el conector del cupón, y mide S11 de UN stub cada vez. '
                                            'Un NanoVNA normal llega a 900 MHz (modo 1 de los tres stubs: 450, 645 y 870 MHz); los de 1,5 o 2,7 GHz miden también los armónicos.')).classes('text-caption texto-sec')
                                ui.label(tr('Para un plástico: imprime tiras planas (cara de abajo sobre la cama), con el mismo material, relleno y orientación que '
                                            'la carcasa, y mide su grosor con un calibre. Sin rendijas: los cuatro taladros de la muestra la centran sobre los tornillos de nailon M3 del cupón; aprieta las tuercas a mano.')).classes('text-caption texto-sec')
                                ui.label(tr('Para precisión: mide sin y con muestra SIN recalibrar ni mover el cable (si recalibras entre medio, el error de la εr se triplica) y, si tu NanoVNA llega, usa el modo 2 o 3 (el error baja a un tercio). Barre unos ±10 % alrededor de la resonancia con el máximo de puntos.')).classes('text-caption texto-aviso')
                                ui.button(tr('STL de las muestras'), icon='view_in_ar',
                                          on_click=lambda: generar_muestras()).props('outline no-caps color=teal').classes('w-full').tooltip(
                                    tr('Tiras de 24 mm de 2, 3 y 4 mm para los tres stubs, con cuatro taladros M3 en las esquinas para sujetarlas con tornillos de nailon al cupón. '
                                       'Imprímelas planas, con el mismo material, relleno y orientación que tu carcasa.'))
                                res_muestras = ui.column().classes('w-full gap-0')
                                with ui.stepper_navigation():
                                    ui.button(tr('Siguiente'), on_click=lambda: pasos_mat.next()).props('color=teal no-caps')
                                    ui.button(tr('Atrás'), on_click=lambda: pasos_mat.previous()).props('flat no-caps')
                            pl = {}
                            with ui.step(tr('Medir sin muestra'), icon='looks_one'):
                                ui.label(tr('Sube el S11 (.s1p) y se busca la resonancia (X = 0 con pendiente positiva) y su resistencia, o escribe la frecuencia y la R que da el NanoVNA.')
                                         ).classes('text-caption texto-sec')
                                with ui.column().classes('w-full gap-1') as bloque_sin_plastico:
                                    ui.upload(label=tr('S11 (.s1p)'), auto_upload=True, max_files=1,
                                              on_upload=lambda e: subir_s11(e, '0')).props('accept=.s1p,.S1P flat bordered').classes('w-full')
                                    with ui.row().classes('w-full no-wrap gap-2'):
                                        pl['f0'] = ui.number(tr('Frecuencia de la resonancia (MHz)'), value=None, format='%.3f').classes('grow')
                                        pl['r0'] = ui.number(tr('R en la resonancia (Ω)'), value=None, format='%.2f').classes('grow')
                                with ui.column().classes('w-full gap-1') as bloque_fr4:
                                    ui.label(tr('Para el FR4 hacen falta al menos dos stubs distintos: sube o escribe la resonancia del modo elegido de cada uno.')).classes('text-caption texto-sec')
                                    for k_s in plastico.STUBS:
                                        with ui.row().classes('w-full no-wrap gap-2 items-center'):
                                            ui.upload(label=tr('S11 de {0}', k_s), auto_upload=True, max_files=1,
                                                      on_upload=lambda e, k=k_s: subir_s11(e, k)).props('accept=.s1p,.S1P flat bordered').classes('w-48')
                                            pl['fr4_' + k_s] = ui.number(tr('Frecuencia de {0} (MHz)', k_s), value=None, format='%.3f').classes('grow')
                                pl['txt0'] = ui.label().classes('text-caption')
                                with ui.stepper_navigation():
                                    ui.button(tr('Siguiente'), on_click=lambda: pasos_mat.next()).props('color=teal no-caps')
                                    ui.button(tr('Atrás'), on_click=lambda: pasos_mat.previous()).props('flat no-caps')
                            with ui.step(tr('Medir con la muestra'), icon='looks_two') as paso_muestra:
                                with ui.row().classes('w-full no-wrap gap-2'):
                                    pl['t'] = ui.number(tr('Grosor de la muestra (mm)'), value=3.0, step=0.1, format='%.2f', min=0.2, max=15).classes('grow')
                                    pl['gap'] = ui.number(tr('Rendija de aire estimada (mm)'), value=0.05, step=0.01, format='%.2f', min=0, max=1).classes('grow')
                                ui.upload(label=tr('S11 (.s1p)'), auto_upload=True, max_files=1,
                                          on_upload=lambda e: subir_s11(e, '1')).props('accept=.s1p,.S1P flat bordered').classes('w-full')
                                with ui.row().classes('w-full no-wrap gap-2'):
                                    pl['f1'] = ui.number(tr('Frecuencia de la resonancia (MHz)'), value=None, format='%.3f').classes('grow')
                                    pl['r1'] = ui.number(tr('R en la resonancia (Ω)'), value=None, format='%.2f').classes('grow')
                                with ui.stepper_navigation():
                                    ui.button(tr('Siguiente'), on_click=lambda: pasos_mat.next()).props('color=teal no-caps')
                                    ui.button(tr('Atrás'), on_click=lambda: pasos_mat.previous()).props('flat no-caps')
                            with ui.step(tr('Resultado'), icon='check_circle'):
                                pl['er_fr4'] = ui.number(tr('εr del FR4 de tu placa'), value=None, step=0.01, format='%.3g', min=2.0, max=8.0).classes('w-full').tooltip(
                                    tr('Déjalo vacío para usar la εr del sustrato del diseño; si mediste antes el FR4 del cupón, se rellena solo.'))
                                btn_plastico = ui.button(tr('Calcular'), icon='calculate').props('color=teal no-caps').classes('w-full')
                                res_plastico = ui.column().classes('w-full gap-1')
                                with ui.stepper_navigation():
                                    ui.button(tr('Atrás'), on_click=lambda: pasos_mat.previous()).props('flat no-caps')
        # -------------------------------------------------------------- 5. Mis diseños
        with ui.tab_panel(t_bib).classes('q-pa-sm'):
            with ui.card().classes('w-full'):
                with ui.row().classes('w-full items-center'):
                    _titulo_card(tr('Mis diseños'), 'folder_special')
                    ui.space()
                    ui.label(biblioteca.carpeta_base()).classes('text-caption texto-sec')
                    ui.button(icon='folder_open', on_click=lambda: os.startfile(biblioteca.carpeta_base())) \
                        .props('flat round dense').tooltip(tr('Abrir la carpeta'))
                    ui.button(icon='refresh', on_click=lambda: refrescar_biblioteca()).props('flat round dense') \
                        .tooltip(tr('Actualizar'))
                columnas = [
                    {'name': 'nombre', 'label': tr('Nombre'), 'field': 'nombre', 'align': 'left', 'sortable': True},
                    {'name': 'tipo', 'label': tr('Tipo'), 'field': 'tipo_txt', 'align': 'left', 'sortable': True},
                    {'name': 'f', 'label': tr('Objetivo [MHz]'), 'field': 'f_txt', 'sortable': True},
                    {'name': 'sim', 'label': tr('Simulada [MHz]'), 'field': 'sim_txt'},
                    {'name': 'fab', 'label': tr('Exportada'), 'field': 'fab_txt'},
                    {'name': 'medidas', 'label': tr('Medidas'), 'field': 'medidas', 'sortable': True},
                    {'name': 'mod', 'label': tr('Modificado'), 'field': 'modificado', 'sortable': True},
                    {'name': 'notas', 'label': tr('Notas'), 'field': 'notas', 'align': 'left',
                     'classes': 'ellipsis', 'style': 'max-width: 260px'},
                ]
                tabla_bib = ui.table(columns=columnas, rows=[], row_key='nombre', selection='single',
                                     pagination=15).classes('w-full').props('dense flat')
                with ui.row().classes('items-center gap-2'):
                    btn_abrir = ui.button(tr('Abrir'), icon='open_in_new').props('color=primary no-caps')
                    btn_carpeta = ui.button(tr('Abrir carpeta'), icon='folder_open').props('outline no-caps')
                    btn_renombrar = ui.button(tr('Renombrar'), icon='drive_file_rename_outline').props('outline no-caps')
                    btn_archivar = ui.button(tr('Archivar'), icon='archive').props('outline color=grey-8 no-caps') \
                        .tooltip(tr('Lo aparta a la subcarpeta _archivados (no borra nada)'))
            with ui.card().classes('w-full'):
                _titulo_card(tr('Notas del diseño abierto'), 'edit_note')
                notas_in = ui.textarea(placeholder=tr('Pedido, fecha de fabricación, qué se cortó, resultados…')) \
                    .classes('w-full').props('autogrow')
                btn_notas = ui.button(tr('Guardar notas'), icon='save').props('outline no-caps')

    # Pie: versión, licencia y enlace al código fuente (la AGPL pide ofrecerlo a quien use el programa por red)
    with ui.row().classes('w-full justify-center items-center gap-2 q-pa-md text-caption texto-sec'):
        ui.label(tr('Chirptenna v{0} · software libre', __version__))
        ui.link(tr('código fuente'), URL_PROYECTO, new_tab=True)
        ui.label('·')
        ui.link(tr('licencia AGPL-3.0'), URL_PROYECTO + '/blob/main/LICENSE', new_tab=True)
        ui.label(tr('· diseños publicados: CC BY-NC 4.0'))

    entradas = {}

    # ================================================================== estado del diseño
    def actualizar_cabecera():
        n = estado['diseno']
        lbl_diseno.text = (f'{n}{" •" if estado["sucio"] else ""}' if n else tr('Diseño sin guardar'))
        lo, hi = banda_actual()
        lbl_resumen.text = tr('{0} · {1:g}–{2:g} MHz', tr(tipos.CATALOGO[estado["clave"]].nombre).split(" (")[0], lo, hi)
        btn_guardar.props(f'color={"orange-9" if (estado["sucio"] or not n) else "primary"}')

    def marcar_cambio():
        estado['sucio'] = True
        actualizar_cabecera()

    # ================================================================== parámetros
    def construir_params():
        cont_params.clear()
        entradas.clear()
        tipo = tipos.CATALOGO[estado['clave']]
        desc.text = tr(tipo.descripcion)
        p_act = estado['params']
        visibles = set(presentacion.parametros_visibles(estado['clave'], p_act))
        basicos = set(guia.basicos(estado['clave'], p_act))
        visibles_p = [p for p in tipo.parametros if p.nombre in visibles]   # el resto no aplica con estos valores

        def campo(p):
            valor = p_act.get(p.nombre, p.defecto)
            with ui.row().classes('w-full no-wrap items-center gap-1'):
                if p.opciones:
                    n = ui.select({k: tr(v) for k, v in p.opciones.items()}, value=int(valor), label=tr(p.etiqueta)).classes('grow')
                else:
                    n = ui.number(tr(p.etiqueta), value=valor, min=p.minimo, max=p.maximo, step=p.paso,
                                  format='%.0f' if p.entero else '%.2f').classes('grow')
                # ayuda del parámetro: burbuja al pinchar el icono (se cierra al pinchar fuera)
                texto_ayuda = tr(guia.ayuda(estado['clave'], p))
                with ui.button(icon='help_outline').props('flat round dense size=sm').classes('ayuda-param'):
                    with ui.menu().props('anchor="top right" self="top left"').classes('q-pa-sm'):
                        ui.label(texto_ayuda).classes('text-body2').style('max-width: 320px')
            n.on_value_change(lambda e, nombre=p.nombre, entero=p.entero: cambiar_param(nombre, e.value, entero))
            entradas[p.nombre] = n

        with cont_params:
            for p in visibles_p:
                if p.nombre in basicos:
                    campo(p)
            if int(p_act.get('integrada', 0)) == 1:
                bloque_importar()
            avanzados = [p for p in visibles_p if p.nombre not in basicos]
            if avanzados:
                exp_av = ui.expansion(tr('Ajustes avanzados ({0})', len(avanzados)), icon='tune',
                                      value=estado.get('avanzados_abiertos', False)).classes('w-full q-mt-sm') \
                    .props('dense')
                exp_av.on_value_change(lambda e: estado.update(avanzados_abiertos=bool(e.value)))
                with exp_av:
                    for p in avanzados:
                        campo(p)

    def cambiar_param(nombre, valor, entero):
        if valor is None or estado.get('silencio'):
            return
        estado['params'][nombre] = int(round(valor)) if entero else float(valor)
        estado['params'].pop('red_L', None)     # la red en L del bucle se calculó para otro anillo: se vuelve a calcular al simular
        marcar_cambio()
        if nombre in tipos.ESCALABLES.get(estado['clave'], ()) and int(estado['params'].get('escalado', 0)) == 1:
            # el usuario fija una medida a mano: si siguiera en «proporcionales», el próximo ajuste la pisaría
            estado['params']['escalado'] = 0
            if 'escalado' in entradas:
                estado['silencio'] = True
                entradas['escalado'].value = 0
                estado['silencio'] = False
            ui.notify(tr('Medidas secundarias pasadas a «Manuales» para respetar el valor que has puesto.'))
        if (estado['clave'] == 'vivaldi' and nombre in tipos.PARAMS_PERFIL_VIVALDI
                and int(estado['params'].get('perfil', 0) or 0) != 0):
            # medida de la Vivaldi puesta a mano: el perfil deja de describirla y el próximo ajuste la pisaría
            estado['params']['perfil'] = 0
            if 'perfil' in entradas:
                estado['silencio'] = True
                entradas['perfil'].value = 0
                estado['silencio'] = False
        if nombre == 'perfil' and int(valor) != 0:
            ajustar()                   # un perfil fija las medidas de la boca y las aletas
            return
        if nombre == 'escalado' and int(valor) == 1:
            ajustar()                   # vuelve a escalar las medidas con la frecuencia actual
            return
        if nombre in ('masa', 'multibanda', 'integrada'):
            # cambia qué medidas se muestran y la masa (o las dos bandas) cambian el tamaño: se reajusta
            construir_params()
            ajustar()
            return
        if nombre in tipos.integracion.SOLO_INTEGRADA and int(estado['params'].get('integrada', 0)) == 1:
            ajustar()                   # el tamaño de la placa y de la zona fija la masa, que mueve la resonancia
            return
        if nombre == 'conector' and tipos.CATALOGO[estado['clave']].familia == 'monopolo':
            ajustar()                   # el conector fija la masa mínima, que mueve la resonancia
            return
        if nombre in ('ajuste', 'alimentacion', 'aligerado'):
            construir_params()
        regenerar()

    def pintar_diseno():
        """Dibuja la antena actual en 2D o en 3D (con la casilla «Explosionada» si es modular)."""
        a = estado.get('antena')
        if a is None:
            return
        en_3d = tog_vista.value == '3d'
        en_car = tog_vista.value == 'carcasa'
        chk_expl.set_visibility(en_3d and bool(a.modulos))
        tog_vcar.set_visibility(en_car)
        if en_car:
            try:
                grafico.update_figure(T(vista_carcasa.figura(a, tipos.sustrato(estado['sustrato']).h, estado['carcasa'], tog_vcar.value)))
                return
            except Exception as ex:                      # sin carcasa para esta antena: se enseña la vista 3D normal
                ui.notify(tr('No se puede dibujar la carcasa: {0}', ex), type='warning', multi_line=True)
                en_3d = True
        if en_3d:
            try:
                grafico.update_figure(T(vista3d.figura(a, tipos.sustrato(estado['sustrato']).h,
                                                       explosionada=bool(chk_expl.value and a.modulos))))
                return
            except Exception as ex:                      # la vista 3D nunca debe impedir ver el diseño
                ui.notify(tr('No se pudo dibujar la vista 3D: {0}', ex), type='warning')
        grafico.update_figure(T(vista.figura_plotly(a)))

    def regenerar():
        try:
            a = tipos.generar(estado['clave'], estado['params'], estado['sustrato'])
        except Exception as ex:      # geometría imposible con estos parámetros
            ui.notify(tr('No se puede generar: {0}', ex), type='negative')
            return
        estado['antena'] = a
        pintar_diseno()
        lo, hi = banda_actual()
        tabla_info.clear()
        with tabla_info:
            bw = a.info.get('ancho_banda_estimado')
            if bw:
                cubre = bw['f_inf_MHz'] <= lo and bw['f_sup_MHz'] >= hi
                holgado = cubre and bw['MHz'] >= 1.5*(hi - lo)
                with ui.row().classes('w-full no-wrap items-center q-mb-xs'):
                    ui.icon('check_circle' if holgado else ('warning' if cubre else 'cancel'),
                            color='positive' if holgado else ('warning' if cubre else 'negative'))
                    ui.label(tr('Banda estimada {0:g}–{1:g} MHz ({2:g} MHz, {3:g} %) · necesaria {4:g}–{5:g} MHz', bw['f_inf_MHz'], bw['f_sup_MHz'], bw['MHz'], bw['porcentaje'], lo, hi)
                             ).classes('text-caption text-weight-medium')
            for etiqueta, valor in presentacion.filas_info(a.info):
                with ui.row().classes('w-full no-wrap justify-between'):
                    ui.label(tr(etiqueta)).classes('text-caption texto-sec')
                    ui.label(valor).classes('text-caption text-weight-medium text-right')
        lista_consejos.clear()
        with lista_consejos:
            for cat, texto in consejos.consejos(a, estado['f_MHz']*1e6, (lo*1e6, hi*1e6)):
                icono, color = ICONOS_CONSEJO.get(cat, ('info', 'grey'))
                with ui.row().classes('items-start no-wrap'):
                    ui.icon(icono, color=color).tooltip(tr(cat))
                    ui.label(tr(texto)).classes('text-caption')
        mostrar_drc()
        mostrar_problemas()
        actualizar_cabecera()
        mostrar_serigrafia()                # la primera línea lleva el tipo y la frecuencia

    ICONOS_PROBLEMA = {'grave': ('error', 'negative', 'text-negative'),
                       'aviso': ('warning', 'orange-8', 'texto-aviso'),
                       'info': ('info', 'blue-grey-6', 'texto-sec')}

    def mostrar_problemas():
        """Problemas conocidos del tipo con estos parámetros (lo que ha fallado en simulación)."""
        cont_problemas.clear()
        lista = problemas.problemas(estado['clave'], estado['params'], estado['f_MHz'])
        with cont_problemas:
            for nivel, texto in lista:
                icono, color, clase = ICONOS_PROBLEMA[nivel]
                with ui.row().classes('items-start no-wrap gap-1'):
                    ui.icon(icono, color=color, size='xs').classes('q-mt-xs')
                    ui.label(tr(texto)).classes(f'text-caption {clase}')
        return lista

    def mostrar_drc():
        a = estado['antena']
        lista_drc.clear()
        if a is None:
            return
        with lista_drc:
            graves = [t for n, t in problemas.problemas(estado['clave'], estado['params'], estado['f_MHz'])
                      if n in ('grave', 'aviso')]
            for t in graves:
                with ui.row().classes('items-start no-wrap'):
                    ui.icon('report', color='negative')
                    ui.label(tr('Problema conocido: ') + tr(t)).classes('text-caption text-negative')
            with ui.row().classes('items-start no-wrap'):
                ui.icon('science', color='blue-grey-6')
                ui.label(tr(problemas.AVISO_GENERAL)).classes('text-caption texto-sec')
            colores = {'ok': 'positive', 'aviso': 'warning', 'error': 'negative', 'info': 'teal'}
            iconos = {'ok': 'check_circle', 'aviso': 'warning', 'error': 'error', 'info': 'build'}
            mensajes = (fabricacion.comprobar(a, estado['reglas']) + [('aviso', m) for m in a.info.get('avisos', [])]
                        + [('info', m) for m in (a.info.get('ajuste') or [])])
            for nivel, msg in mensajes:
                with ui.row().classes('items-start no-wrap'):
                    ui.icon(iconos[nivel], color=colores[nivel])
                    ui.label(tr(msg)).classes('text-caption')

    def elegir_tipo(clave):
        """Desde la galería: pone el tipo (lo dimensiona para la banda actual) y pasa a la pestaña Diseño."""
        if sel_tipo.value != clave:
            sel_tipo.value = clave           # dispara cambiar_tipo
        pestanas.set_value(t_diseno)

    def cambiar_tipo(e):
        if estado.get('silencio'):
            return
        estado['clave'] = e.value
        estado['params'] = tipos.CATALOGO[e.value].defectos()
        aviso_ajuste.text = ''
        marcar_cambio()
        construir_params()
        ajustar()

    def banda_actual():
        return estado['f_MHz'] - estado['bw_MHz']/2, estado['f_MHz'] + estado['bw_MHz']/2

    def mostrar_rango():
        lo, hi = banda_actual()
        rango.text = tr('{0:g}–{1:g} MHz', lo, hi)

    def cambiar_banda(e):
        if estado.get('silencio_banda'):
            return
        b = BANDAS[e.value]
        if b is not None:
            estado['silencio_banda'] = True
            f_in.value = (b[0] + b[1])/2
            bw_in.value = b[1] - b[0]
            estado['silencio_banda'] = False
            estado['f_MHz'], estado['bw_MHz'] = (b[0] + b[1])/2, b[1] - b[0]
            mostrar_rango()
            marcar_cambio()
            ajustar()

    def cambiar_f(e):
        if e.value and not estado.get('silencio_banda'):
            estado['f_MHz'] = float(e.value)
            mostrar_rango()
            marcar_cambio()

    def cambiar_bw(e):
        if e.value and not estado.get('silencio_banda'):
            estado['bw_MHz'] = float(e.value)
            mostrar_rango()
            marcar_cambio()
            regenerar()

    def poner_params(p):
        estado['params'] = p
        estado['silencio'] = True           # no regenerar por cada campo que se actualiza
        try:
            for nombre, n in entradas.items():
                if nombre in p and n.value != p[nombre]:
                    n.set_value(p[nombre])
        finally:
            estado['silencio'] = False
        regenerar()

    def ajustar():
        estado['params'].pop('red_L', None)
        p = tipos.dimensionar(estado['clave'], estado['f_MHz']*1e6, estado['params'], estado['sustrato'])
        aviso_ajuste.text = p.pop('_aviso', '')
        poner_params(p)

    def ampliar_bw():
        p, msg = tipos.ajustar_ancho_banda(estado['clave'], estado['f_MHz']*1e6, estado['bw_MHz']*1e6,
                                           estado['params'], estado['sustrato'])
        aviso_ajuste.text = msg
        ui.notify(msg, type='positive' if msg.startswith((tr('Ya'), tr('Ancho'))) else 'warning', multi_line=True)
        marcar_cambio()
        poner_params(p)

    # ================================================================== biblioteca
    def nombre_actual():
        return biblioteca.nombre_valido(nombre_in.value)

    def guardar_diseno(forzar=False):
        """Guarda el diseño con el nombre de la barra. Pide confirmación antes de pisar otro diseño."""
        nombre = nombre_actual()
        if nombre != nombre_in.value:
            nombre_in.value = nombre
        if not forzar and nombre != estado['diseno'] and biblioteca.existe(nombre):
            confirmar(tr('Ya hay un diseño llamado «{0}». ¿Sustituir su geometría por la actual? Sus simulaciones, medidas y notas se conservan.', nombre), lambda: guardar_diseno(True))
            return False
        a = estado['antena']
        biblioteca.guardar(nombre, estado['clave'], estado['params'], estado['sustrato'], estado['reglas'],
                           estado['f_MHz'], estado['bw_MHz'], info=a.info if a else None,
                           serigrafia=estado['serigrafia'], carcasa=estado['carcasa'])
        estado['diseno'] = nombre
        estado['sucio'] = False
        actualizar_cabecera()
        mostrar_serigrafia()
        refrescar_biblioteca()
        mostrar_medidas()
        notas_in.value = (biblioteca.cargar(nombre) or {}).get('notas', '')
        ui.notify(tr('Diseño «{0}» guardado', nombre), type='positive')
        return True

    def asegurar_guardado():
        """Para medir o exportar hace falta un diseño guardado: lo guarda si no lo está."""
        if estado['diseno'] and estado['diseno'] == nombre_actual():
            if estado['sucio']:
                guardar_diseno(True)
            return True
        return guardar_diseno()

    def confirmar(texto, accion):
        with ui.dialog() as dlg, ui.card():
            ui.label(texto)
            with ui.row().classes('w-full justify-end'):
                ui.button(tr('Cancelar'), on_click=dlg.close).props('flat no-caps')
                ui.button(tr('Sí'), on_click=lambda: (dlg.close(), accion())).props('color=primary no-caps')
        dlg.open()

    def abrir_diseno(nombre, avisar=True):
        d = biblioteca.cargar(nombre)
        if not d or d.get('tipo') not in tipos.CATALOGO:
            ui.notify(tr('No se puede abrir «{0}»', nombre), type='negative')
            return
        estado.update(clave=d['tipo'], sustrato=d.get('sustrato', SUSTRATO_POR_DEFECTO),
                      reglas=d.get('reglas', fabricacion.REGLAS_POR_DEFECTO),
                      f_MHz=float(d['f_objetivo_MHz']), bw_MHz=float(d['ancho_banda_MHz']))
        params = tipos.CATALOGO[d['tipo']].defectos()
        params.update(d.get('parametros', {}))
        estado['params'] = params
        estado['silencio'] = estado['silencio_banda'] = True
        try:
            sel_tipo.value = d['tipo']
            f_in.value = estado['f_MHz']
            bw_in.value = estado['bw_MHz']
            banda.value = _banda_de(estado['f_MHz'], estado['bw_MHz'])
            sel_sus.value = _opcion_sustrato(estado['sustrato'])
            v = materiales.valores_personalizado(estado['sustrato'])
            if v:
                num_er.value, num_tand.value, num_h.value = v
            fila_pers.set_visibility(v is not None)
            sel_reg.value = estado['reglas']
            nombre_in.value = nombre
        finally:
            estado['silencio'] = estado['silencio_banda'] = False
        aviso_ajuste.text = ''
        mostrar_rango()
        construir_params()
        estado['diseno'] = nombre
        regenerar()                          # sin reajustar: se respeta la geometría guardada
        poner_serigrafia(d.get('serigrafia'))
        poner_carcasa(d.get('carcasa'))
        estado['sucio'] = False
        actualizar_cabecera()
        mostrar_serigrafia()
        notas_in.value = d.get('notas', '')
        res_export.clear()
        res_asist.clear()
        sim_g = biblioteca.leer_simulacion(nombre)
        res_sim.clear()
        registro.clear()
        if sim_g:
            registro.push(tr('Simulación guardada con el diseño ({0}).', sim_g[0].get("precision", "")))
            sim['dir'] = biblioteca.carpeta(nombre, 'simulacion')
            pintar_simulacion(*sim_g)
        mostrar_medidas()
        pestanas.value = t_diseno
        if avisar:
            ui.notify(tr('Diseño «{0}» abierto', nombre), type='positive')

    def refrescar_biblioteca():
        filas = []
        for d in biblioteca.listar():
            t = tipos.CATALOGO.get(d['tipo'])
            filas.append(dict(d, tipo_txt=t.nombre.split(' (')[0] if t else d['tipo'],
                              f_txt=f"{d['f_objetivo_MHz']:g}" if d['f_objetivo_MHz'] else '',
                              sim_txt=f"{d['simulado']:g}" if d['simulado'] else '—',
                              fab_txt=tr('sí') if d['fabricado'] else '—'))
        tabla_bib.rows = filas
        tabla_bib.update()

    def seleccionado():
        if not tabla_bib.selected:
            ui.notify(tr('Elige un diseño de la lista'), type='warning')
            return None
        return tabla_bib.selected[0]['nombre']

    def renombrar_click():
        n = seleccionado()
        if not n:
            return
        with ui.dialog() as dlg, ui.card():
            nuevo = ui.input(tr('Nuevo nombre'), value=n).classes('w-64')

            def hacer():
                try:
                    final = biblioteca.renombrar(n, nuevo.value)
                except Exception as ex:
                    ui.notify(str(ex), type='negative')
                    return
                dlg.close()
                if estado['diseno'] == n:
                    estado['diseno'] = final
                    nombre_in.value = final
                    actualizar_cabecera()
                refrescar_biblioteca()
            with ui.row().classes('w-full justify-end'):
                ui.button(tr('Cancelar'), on_click=dlg.close).props('flat no-caps')
                ui.button(tr('Renombrar'), on_click=hacer).props('color=primary no-caps')
        dlg.open()

    def archivar_click():
        n = seleccionado()
        if not n:
            return

        def hacer():
            biblioteca.archivar(n)
            if estado['diseno'] == n:
                estado['diseno'] = None
                actualizar_cabecera()
                mostrar_medidas()
            refrescar_biblioteca()
            ui.notify(tr('«{0}» movido a _archivados', n), type='positive')
        confirmar(tr('¿Archivar «{0}»? Se mueve a la subcarpeta _archivados; no se borra nada.', n), hacer)

    def guardar_notas():
        if not estado['diseno']:
            ui.notify(tr('Guarda primero el diseño'), type='warning')
            return
        biblioteca.guardar_notas(estado['diseno'], notas_in.value or '')
        refrescar_biblioteca()
        ui.notify(tr('Notas guardadas'), type='positive')

    # ================================================================== simulación
    sim = {'proc': None, 'lineas': [], 'carpeta': None, 'diseno': None}

    def lector(proc):
        for linea in proc.stdout:
            linea = linea.rstrip()
            if linea.startswith('PROGRESO '):
                sim['lineas'].append(linea[9:])
        proc.wait()

    def simular_click():
        if sim['proc'] is not None or onda['proc'] is not None:
            ui.notify(tr('Ya hay una simulación en marcha'), type='warning')
            return
        motor = sel_motor.value if matlab_ok else 'openems'
        if motor != 'openems':
            motivo = simular_matlab.no_soporta(estado['antena'], tipos.sustrato(estado['sustrato']))
            if motivo:
                ui.notify(tr('MATLAB no puede simular esta antena: {0}.', motivo), type='warning', multi_line=True)
                return
        carpeta = os.path.join(DIR_SALIDAS, '_simulaciones', time.strftime('%Y%m%d_%H%M%S'))
        os.makedirs(carpeta, exist_ok=True)
        # los resultados que se sabe que dependen de la malla (dos bandas, paneles, arrays) se verifican siempre
        sensible = (int(estado['params'].get('multibanda', 0) or 0) == 1
                    or tipos.CATALOGO[estado['clave']].familia in ('panel', 'array'))
        trabajo = {'clave': estado['clave'], 'parametros': estado['params'], 'sustrato': estado['sustrato'],
                   'f_obj_Hz': estado['f_MHz']*1e6, 'precision': sel_prec.value, 'ajustar': chk_ajustar.value,
                   'carcasa': carcasa.completar(estado['carcasa']) if chk_carcasa.value else None,
                   'verificar_malla': bool(chk_malla.value or sensible), 'entorno': list(sel_entorno.value or []), 'tolerancias': bool(chk_tol.value),
                   'banda_MHz': list(banda_actual()), 'salida': carpeta, 'motor': motor}
        ruta = os.path.join(carpeta, 'trabajo.json')
        with open(ruta, 'w', encoding='utf-8') as fh:
            json.dump(trabajo, fh, ensure_ascii=False, default=float)
        registro.clear()
        if motor == 'matlab':
            registro.push(tr('Simulando {0} a {1:g} MHz con MATLAB…', tr(tipos.CATALOGO[estado["clave"]].nombre), estado["f_MHz"]))
        else:
            registro.push(tr('Simulando {0} a {1:g} MHz ({2}{3}{4})…', tr(tipos.CATALOGO[estado["clave"]].nombre),
                             estado["f_MHz"], sel_prec.value, tr(', con ajuste') if chk_ajustar.value else '',
                             ', GPU' if chk_gpu.value else '') + (tr(' y después con MATLAB') if motor == 'ambos' else ''))
        entorno = dict(os.environ, PYTHONIOENCODING='utf-8', CHIRPTENNA_IDIOMA=i18n.idioma(),
                       ANTENAS_GPU='1' if chk_gpu.value else '0')
        proc = subprocess.Popen([sys.executable, '-u', '-m', 'antenas.simular_cli', ruta], cwd=RAIZ, env=entorno,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8',
                                errors='replace', creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        # el resultado se guarda en el diseño que estaba abierto (y sin cambios) al lanzarla
        sim.update(proc=proc, lineas=[], carpeta=carpeta, t0=time.time(),
                   diseno=estado['diseno'] if not estado['sucio'] else None)
        threading.Thread(target=lector, args=(proc,), daemon=True).start()
        btn_sim.props('loading')

    def vigilar():
        while sim['lineas']:
            registro.push(sim['lineas'].pop(0))
        proc = sim['proc']
        if proc is not None and proc.poll() is not None and not sim['lineas']:
            sim['proc'] = None
            btn_sim.props(remove='loading')
            terminar_simulacion(sim['carpeta'], sim['diseno'])

    def terminar_simulacion(carpeta, diseno):
        ruta = os.path.join(carpeta, 'resultado.json')
        res_sim.clear()
        if not os.path.exists(ruta):
            registro.push(tr('La simulación terminó sin resultado (mira la consola).'))
            return
        r = json.load(open(ruta, encoding='utf-8'))
        if not r.get('ok'):
            registro.push(tr('Error: {0}', r.get("error")))
            ui.notify(tr('Error en la simulación: {0}', r.get("error")), type='negative', multi_line=True)
            return
        if diseno and biblioteca.existe(diseno):
            biblioteca.guardar_simulacion(diseno, carpeta)
            registro.push(tr('Resultado guardado en el diseño «{0}».', diseno))
            refrescar_biblioteca()
            if diseno == estado['diseno']:
                mostrar_medidas()
        else:
            registro.push(tr('El diseño no estaba guardado (o cambió durante la simulación): '
                          'el resultado queda solo en salidas/_simulaciones.'))
        sim['dir'] = biblioteca.carpeta(diseno, 'simulacion') if diseno and biblioteca.existe(diseno) else carpeta
        pintar_simulacion(r, dict(np.load(os.path.join(carpeta, 'datos.npz'))))
        ui.notify(tr('Simulación terminada'), type='positive')

    def antena_simulada(r):
        """Geometría que se simuló (con los parámetros ajustados, si los hay); si no se puede, la actual."""
        clave = r.get('clave') or estado['clave']
        q = {k: v for k, v in (r.get('parametros') or {}).items() if not str(k).startswith('_')}
        if q and clave in tipos.CATALOGO:
            try:
                p = tipos.CATALOGO[clave].defectos()
                p.update(q)
                return tipos.generar(clave, p, estado['sustrato'])
            except Exception:
                pass
        return estado['antena']

    def exportar_diagrama(r, d):
        """F4.6: CSV (θ, φ, directividad y ganancia en dBi) del diagrama simulado."""
        try:
            nombre = estado['diseno'] or 'antena'
            carpeta = biblioteca.carpeta(nombre, 'fabricacion') if estado['diseno'] and biblioteca.existe(nombre) \
                else os.path.join(tempfile.gettempdir(), 'antenas_diagramas')
            os.makedirs(carpeta, exist_ok=True)
            ruta = os.path.join(carpeta, f'{biblioteca.nombre_valido(nombre)}_diagrama.csv')
            g_max = diagrama.exportar_csv(ruta, r, d)
        except Exception as ex:
            ui.notify(tr('No se pudo exportar el diagrama: {0}', ex), type='negative')
            return
        ui.notify(tr('Diagrama guardado en {0} (ganancia máxima {1:.2f} dBi)', ruta, g_max), type='positive')
        ui.download(ruta)

    def calcular_red(ant, r, d, caja):
        """F4.2: red en L (valores E24) por circuito con la impedancia simulada, para antenas con la red en π."""
        caja.clear()
        lo, hi = banda_actual()
        f_obj = (lo + hi)/2*1e6 if lo and hi else float(r['f_resonancia_MHz'])*1e6
        try:
            sol = simulacion.red_adaptacion(ant, d['f'], d['zin'], f_obj, tipos.sustrato(estado['sustrato']))
        except Exception as ex:
            sol = None
            ui.notify(tr('No se pudo calcular la red: {0}', ex), type='negative')
        with caja:
            if sol is None:
                ui.label(tr('No hay red que mejore esta antena con los componentes de la red en π.')).classes('text-caption texto-aviso')
                return
            ok = sol['s11_peor_dB'] <= -10
            with ui.row().classes('items-start no-wrap'):
                ui.icon('check_circle' if ok else 'warning', color='positive' if ok else 'warning')
                ui.label(tr('Red de adaptación: {0}. S11 en {1:g} MHz: {2:g} dB (sin red, {3:g} dB); con componentes ±5 %, peor caso {4:g} dB. '
                            'Banda a −10 dB con ±5 %: {5}. Calculada por circuito con la impedancia simulada, no con otra simulación; '
                            'deja sin montar la otra derivación.',
                            '; '.join(f"{q['ref']} = {q['valor']} ({q['descripcion']})" for q in sol['piezas']), f_obj/1e6, sol['s11_dB'],
                            sol['s11_sin_red_dB'], sol['s11_peor_dB'],
                            tr('{0:g}–{1:g} MHz', *sol['banda_peor_MHz']) if sol['banda_peor_MHz'] else tr('ninguna'))
                         ).classes('text-caption')

    def _g(x):
        """Número de un resultado, o «—» si el motor no lo da (MATLAB no calcula ganancia ni eficiencia)."""
        return '—' if x is None else f'{x:g}'

    # ---------------------------------------------------------------- la onda radiada (opcional)
    onda = {'proc': None, 'lineas': [], 'dir': None, 'error': None}

    def lector_onda(proc, lineas):
        for linea in proc.stdout:
            if linea.startswith('PROGRESO '):
                lineas.append(linea[9:].rstrip())
        proc.wait()

    def calcular_onda():
        if sim['proc'] is not None or onda['proc'] is not None:
            ui.notify(tr('Ya hay una simulación en marcha'), type='warning')
            return
        entorno_p = dict(os.environ, PYTHONIOENCODING='utf-8', CHIRPTENNA_IDIOMA=i18n.idioma(), ANTENAS_GPU='1' if chk_gpu.value else '0')
        lineas = []
        proc = subprocess.Popen([sys.executable, '-u', '-m', 'antenas.onda_cli', sim['dir']], cwd=RAIZ, env=entorno_p,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8',
                                errors='replace', creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        onda.update(proc=proc, lineas=lineas, dir=sim['dir'], error=None, ultima=tr('Calculando la onda…'))
        threading.Thread(target=lector_onda, args=(proc, lineas), daemon=True).start()
        tarjeta_onda.refresh()

    def cancelar_onda():
        proc, onda['proc'] = onda['proc'], None
        if proc is not None and proc.poll() is None:
            if os.name == 'nt':       # con sus hijos: matar solo Python deja el openEMS.exe de la GPU trabajando
                subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
            else:
                proc.kill()
        tarjeta_onda.refresh()

    def vigilar_onda():
        proc = onda['proc']
        if proc is None:
            return
        while onda['lineas']:
            onda['ultima'] = onda['lineas'].pop(0)
            if 'estado' in onda and not onda['estado'].is_deleted:
                onda['estado'].text = onda['ultima']
        if proc.poll() is not None:
            onda['proc'] = None
            if proc.returncode:
                onda['error'] = onda.get('ultima')
            tarjeta_onda.refresh()

    @ui.refreshable
    def tarjeta_onda():
        if not sim.get('mostrada') or sim['mostrada'][0].get('motor') == 'matlab':
            return
        ruta = os.path.join(sim.get('dir') or '', 'onda.html')
        with ui.card().classes('w-full'):
            ui.label(tr('La onda radiada')).classes('text-weight-medium')
            if onda['proc'] is not None and onda['dir'] == sim.get('dir'):
                with ui.row().classes('items-center'):
                    ui.spinner()
                    onda['estado'] = ui.label(onda.get('ultima', '')).classes('text-caption')
                    ui.button(tr('Cancelar'), on_click=cancelar_onda).props('outline dense no-caps')
                return
            if os.path.exists(ruta):
                with open(ruta, encoding='utf-8') as fh:
                    pagina_onda = fh.read()
                marco = ui.element('iframe').classes('w-full max-w-3xl').style('aspect-ratio: 4 / 3.5; border: 0; border-radius: 8px')
                marco._props['srcdoc'] = pagina_onda
                marco.update()
                return
            if onda['error'] and onda['dir'] == sim.get('dir'):
                ui.label(tr('Sin animación: {0}', onda['error'])).classes('text-caption texto-aviso')
            ui.label(tr('Opcional: repite la simulación guardando el campo y lo anima. Tarda desde medio minuto hasta varios minutos, '
                        'según la antena; sin GPU, bastante más.')).classes('text-caption texto-sec')
            boton = ui.button(tr('Ver la onda'), icon='waves', on_click=calcular_onda).props('outline no-caps')
            if not os.path.exists(os.path.join(sim.get('dir') or '', 'trabajo.json')):
                boton.disable()

    def pintar_simulacion(r, d):
        sim['mostrada'] = (r, d)            # para repintarla al cambiar de tema
        lo, hi = banda_actual()
        res_sim.clear()
        with res_sim:
            with ui.card().classes('w-full'):
                for av in r.get('avisos', []):
                    with ui.row().classes('items-start no-wrap'):
                        ui.icon('warning', color='warning')
                        ui.label(av).classes('text-caption')
                filas = [(tr('Resonancia'), tr('{0:g} MHz ({1})', r['f_resonancia_MHz'], r.get('criterio') or 'centro de banda')),
                         (tr('Banda a −10 dB'), '—' if not r['banda_MHz'] else
                          tr('{0:g}–{1:g} MHz ({2:g} MHz)', r['banda_MHz'][0], r['banda_MHz'][1], r['ancho_banda_MHz'])),
                         (tr('Banda necesaria'), tr('{0:g}–{1:g} MHz', lo, hi)),
                         (tr('S11 mínimo'), tr('{0:g} dB a {1:g} MHz', r['s11_min_dB'], r['f_min_s11_MHz'])),
                         (tr('Directividad / ganancia'), tr('{0} / {1} dBi', _g(r['directividad_dBi']), _g(r['ganancia_dBi']))),
                         (tr('Eficiencia de radiación / total'),
                          f"{_g(r['eficiencia_radiacion_%'])} % / {_g(r['eficiencia_total_%'])} %"),
                         (tr('Malla / tiempo'), tr('{0:.2f} M celdas, paso {1} mm, {2:g} s', r['celdas']/1e6, r['paso_malla_mm'], r['tiempo_s'])
                          if r.get('motor') != 'matlab' else tr('paso {0:g} mm, {1:g} s', r['paso_malla_mm'], r['tiempo_s']))]
                if r.get('motor') == 'matlab':
                    filas.insert(0, (tr('Motor'), tr('MATLAB (Antenna Toolbox, método de momentos)')))
                mt = r.get('matlab')
                if mt and mt.get('error'):
                    with ui.row().classes('items-start no-wrap'):
                        ui.icon('warning', color='warning')
                        ui.label(tr('No se pudo simular con MATLAB: {0}', mt['error'])).classes('text-caption')
                elif mt:
                    df = 100*(mt['f_resonancia_MHz']/r['f_resonancia_MHz'] - 1)
                    dd = None if mt['directividad_dBi'] is None or r['directividad_dBi'] is None else mt['directividad_dBi'] - r['directividad_dBi']
                    ok_m = abs(df) <= 5 and (dd is None or abs(dd) <= 1.0)
                    with ui.row().classes('items-start no-wrap'):
                        ui.icon('check_circle' if ok_m else 'warning', color='positive' if ok_m else 'warning')
                        ui.label(tr('MATLAB (momentos) frente a openEMS (FDTD): resonancia {0:g} frente a {1:g} MHz ({2:+.1f} %), S11 mínimo {3:g} frente a '
                                    '{4:g} dB, directividad {5} frente a {6} dBi{7}. {8}',
                                    mt['f_resonancia_MHz'], r['f_resonancia_MHz'], df, mt['s11_min_dB'], r['s11_min_dB'], _g(mt['directividad_dBi']),
                                    _g(r['directividad_dBi']), '' if dd is None else tr(' (Δ {0:+.2f} dB)', dd),
                                    tr('Los dos motores coinciden dentro del margen esperado (5 % en frecuencia, 1 dB en directividad).') if ok_m else
                                    tr('Difieren más de lo esperado (5 % o 1 dB): MATLAB con malla gruesa sale hasta un 5–9 % alto en frecuencia; '
                                       'si la diferencia es mayor, desconfía de los dos y mide la placa.'))
                                 ).classes('text-caption' + ('' if ok_m else ' texto-aviso'))
                if len(d.get('theta', [])) and len(d.get('phi', [])):
                    ui.button(tr('Exportar diagrama (CSV)'), icon='file_download', on_click=lambda: exportar_diagrama(r, d)) \
                        .props('outline dense no-caps')
                red = r.get('red')
                if red:
                    with ui.row().classes('items-start no-wrap'):
                        ui.icon('electrical_services', color='primary')
                        ui.label(tr('Red de adaptación: Z1 en serie = {0}; {1} a masa = {2}. S11 en el objetivo {3:g} dB (sin la red, {4:g} dB); '
                                    'los componentes pierden el {5:.0f} % de la potencia. Calculada por circuito con la impedancia simulada del anillo '
                                    '(Q de 250 en los condensadores y de 40 en las bobinas); monta estos valores en Z1 y {1} y deja la otra derivación sin montar.',
                                    ajuste.texto_componente(*red['serie']), red['posicion'], ajuste.texto_componente(*red['derivacion']),
                                    red['s11_dB'], red['s11_sin_red_dB'], 100*(1 - red.get('eficiencia_red', 1.0)))
                                 ).classes('text-caption')
                if not red:
                    ant_s = antena_simulada(r)
                    comps = {c['ref'] for c in (ant_s.ajuste or {}).get('componentes', [])}
                    if {'Z1', 'Z2', 'Z3'} <= comps and ant_s.puerto.get('largo_linea_mm') and 'zin' in d:
                        caja_red = ui.column().classes('w-full gap-1')
                        ui.button(tr('Calcular red de adaptación'), icon='electrical_services',
                                  on_click=lambda a=ant_s, c=caja_red: calcular_red(a, r, d, c)).props('outline dense no-caps')
                tol = r.get('tolerancias')
                if tol and tol.get('error'):
                    with ui.row().classes('items-start no-wrap'):
                        ui.icon('warning', color='warning')
                        ui.label(tr('No se pudo analizar las tolerancias: {0}', tol['error'])).classes('text-caption')
                elif tol:
                    veredicto = {'cubre': (tr('Cubre la banda con margen aunque la fabricación se desvíe dentro de esas tolerancias.'), 'check_circle', 'positive'),
                                 'justo': (tr('Justo: la antena nominal cubre la banda, pero con esas tolerancias puede quedarse fuera. Deja margen o prevé ajustarla tras fabricar.'), 'warning', 'warning'),
                                 'no_cubre': (tr('No cubre la banda: necesita ajuste tras fabricar (o una antena de más banda).'), 'cancel', 'negative')}[tol['veredicto']]
                    with ui.row().classes('items-start no-wrap'):
                        ui.icon(veredicto[1], color=veredicto[2])
                        ui.label(veredicto[0]).classes('text-caption text-weight-medium')
                    ui.label(tr('Tolerancias de fabricación: desplazamiento máximo de la frecuencia {0}; suma cuadrática {1:.1f} %. Banda que sobrevive: {2}.',
                                '; '.join(tr('{0} {1:.1f} %', tr(f['etiqueta']), f['max_df_pct']) for f in tol['filas']), tol['df_total_pct'],
                                tr('{0:g}–{1:g} MHz', *tol['banda_sobrevive_MHz']) if tol['banda_sobrevive_MHz'] else tr('ninguna'))
                             ).classes('text-caption')
                ca = r.get('carcasa')
                if ca and ca.get('error'):
                    with ui.row().classes('items-start no-wrap'):
                        ui.icon('warning', color='warning')
                        ui.label(tr('No se pudo simular la carcasa: {0}', ca['error'])).classes('text-caption')
                elif ca:
                    with ui.row().classes('items-start no-wrap'):
                        ui.icon('inventory_2', color='positive')
                        ui.label(tr('Antena ajustada con la carcasa puesta ({0}, pared de {1:g} mm): resuena en {2:g} MHz; sin la carcasa lo haría en {3:g} MHz '
                                    '({4:+.1f} %). Eficiencia de radiación {5:g} % con ella y {6:g} % sin ella. Si cambias el material o la pared, vuelve a ajustar.',
                                    ca['parametros']['material'], ca['parametros']['pared'], ca['f_con_MHz'], ca['f_sin_MHz'], 100*(ca['f_sin_MHz']/ca['f_con_MHz'] - 1),
                                    ca['eta_con_%'], ca['eta_sin_%'])).classes('text-caption')
                    if ca['parametros']['material'] != carcasa.PERSONALIZADO:
                        ui.label(tr('Material genérico: son valores de tabla sin medir. Mide el tuyo con el cupón C y vuelve a ajustar con él.')).classes('text-caption texto-aviso')
                    if 'f_sin_metal_MHz' in ca:
                        d_met = 100*(ca['f_con_MHz']/ca['f_sin_metal_MHz'] - 1)
                        gr_met = abs(d_met) > 1.0 or abs(ca['eta_con_%'] - ca['eta_sin_metal_%']) > 5
                        with ui.row().classes('items-start no-wrap'):
                            ui.icon('warning' if gr_met else 'check_circle', color='warning' if gr_met else 'positive')
                            ui.label(tr('Tornillos de metal ({0}, {1}): con ellos resuena en {2:g} MHz y sin ellos, con el mismo plástico, en {3:g} MHz ({4:+.1f} %); '
                                        'eficiencia {5:g} % frente a {6:g} %. Si pesan, aleja la placa de las esquinas (más holgura), cambia el cierre o pega la tapa.',
                                        tr(carcasa.FIJACIONES[ca['parametros']['fijacion']]).split(' (')[0], ca['parametros']['tornillo'],
                                        ca['f_con_MHz'], ca['f_sin_metal_MHz'], d_met, ca['eta_con_%'], ca['eta_sin_metal_%'])
                                     ).classes('text-caption' + (' texto-aviso' if gr_met else ''))
                en = r.get('entorno')
                if en and en.get('error'):
                    with ui.row().classes('items-start no-wrap'):
                        ui.icon('warning', color='warning')
                        ui.label(tr('No se pudo simular el entorno: {0}', en['error'])).classes('text-caption')
                elif en:
                    grave = en['df_pct'] < -5 or abs(en['eta_con_%'] - en['eta_sin_%']) > 20
                    with ui.row().classes('items-start no-wrap'):
                        ui.icon('warning' if grave else 'check_circle', color='warning' if grave else 'positive')
                        ui.label(tr('Con {0}: la frecuencia pasa de {1:g} a {2:g} MHz ({3:+.1f} %), la eficiencia de radiación de {4:g} a {5:g} % y la ganancia de '
                                    '{6:g} a {7:g} dBi. Una carcasa o una mano lo bajan y lo empeoran: deja margen y vuelve a ajustar con ellas puestas.',
                                    ', '.join(tr(entorno.PREDEFINIDOS[n]).split(' (')[0] for n in en['nombres']), en['f_sin_MHz'], en['f_con_MHz'],
                                    en['df_pct'], en['eta_sin_%'], en['eta_con_%'], en['ganancia_sin_dBi'], en['ganancia_con_dBi'])
                                 ).classes('text-caption' + (' texto-aviso' if grave else ''))
                v = r.get('verificacion_malla')
                if v and v.get('error'):
                    with ui.row().classes('items-start no-wrap'):
                        ui.icon('warning', color='warning')
                        ui.label(tr('No se pudo verificar la malla: {0}', v['error'])).classes('text-caption')
                elif v:
                    detalle = '; '.join(
                        (tr('paso ×{0:g}: Δf {1:+.1f} %, ΔS11 {2} dB', x['factor'], x['dif_f_pct'],
                            ' / '.join(f'{d:+.1f}' for d in x['dif_s11_dB']))
                         if v.get('compara_f', True) else
                         tr('paso ×{0:g}: ΔS11 {1} dB', x['factor'], ' / '.join(f'{d:+.1f}' for d in x['dif_s11_dB'])))
                        for x in v['filas'])
                    sens = v['veredicto'] == 'sensible'
                    with ui.row().classes('items-start no-wrap'):
                        ui.icon('warning' if sens else 'check_circle', color='warning' if sens else 'positive')
                        ui.label((tr('El resultado depende de la malla: no te fíes de un solo punto, mide la antena. ')
                                  if sens else tr('El resultado no depende de la malla. ')) + '(' + detalle + ')'
                                 ).classes('text-caption' + (' texto-aviso' if sens else ''))
                cubre = bool(r['banda_MHz']) and r['banda_MHz'][0] <= lo and r['banda_MHz'][1] >= hi
                with ui.row().classes('items-center no-wrap'):
                    ui.icon('check_circle' if cubre else 'cancel', color='positive' if cubre else 'negative')
                    ui.label(tr('La simulación cubre la banda') if cubre else tr('La simulación NO cubre la banda entera')
                             ).classes('text-caption text-weight-medium')
                with ui.grid(columns=2).classes('w-full gap-x-4 gap-y-0'):
                    for k, v in filas:
                        ui.label(tr(k)).classes('text-caption texto-sec')
                        ui.label(v).classes('text-caption text-weight-medium')
                if r.get('historial'):
                    ui.label(tr('Ajuste: ') + ' → '.join(tr('{0} mm: {1} MHz ({2:+} %)', h['escala_mm'], h['f_resonancia_MHz'], h['error_%']) for h in r['historial'])
                             ).classes('text-caption')
                    ui.button(tr('Aplicar los parámetros ajustados'), icon='done_all',
                              on_click=lambda q=r['parametros']: aplicar_ajustados(q)) \
                        .props('outline color=deep-purple no-caps')
            tarjeta_onda()
            with ui.row().classes('w-full wrap gap-2'):
                banda = (lo*1e6, hi*1e6)
                f_obj = estado['f_MHz']*1e6
                if 'f_matlab' in d:
                    ui.plotly(T(graficas.s11_motores(d['f'], d['s11'], d['f_matlab'], d['s11_matlab'], banda))
                              ).classes('grow basis-[300px] h-[300px]')
                else:
                    ui.plotly(T(graficas.s11(d['f'], d['s11'], banda))).classes('grow basis-[300px] h-[300px]')
                ui.plotly(T(graficas.roe(d['f'], d['s11'], banda, f_obj))).classes('grow basis-[300px] h-[300px]')
                ui.plotly(T(graficas.smith(d['f'], d['s11'], banda, f_obj))).classes('grow basis-[300px] h-[300px]')
            if d['d'].size:
                with ui.row().classes('w-full wrap gap-2'):
                    ui.plotly(T(graficas.cortes_polares(d['theta'], d['phi'], d['d']))).classes('grow basis-[320px] h-[420px]')
                    ui.plotly(T(vista3d.figura(antena_simulada(r), tipos.sustrato(estado['sustrato']).h,
                                               diagrama=(d['theta'], d['phi'], d['d'])))
                              ).classes('grow basis-[420px] h-[420px]')

    def repintar_graficas():
        """Vuelve a dibujar las gráficas visibles con el tema actual."""
        if estado['antena'] is not None:
            pintar_diseno()
        if sim.get('mostrada'):
            pintar_simulacion(*sim['mostrada'])
        pintar_comparacion()
        res_asist.clear()                   # la carta de Smith del asistente se rehace al volver a analizar

    def aplicar_ajustados(q):
        marcar_cambio()
        poner_params({k: v for k, v in q.items() if not k.startswith('_')})
        ui.notify(tr('Parámetros ajustados aplicados. Guarda el diseño para conservarlos.'), type='positive')

    ui.timer(0.5, vigilar)
    ui.timer(0.5, vigilar_onda)

    # ================================================================== medidas
    visibles = {}            # fichero -> mostrar en la comparación

    def mostrar_medidas():
        lista_medidas.clear()
        cont_comparacion.clear()
        n = estado['diseno']
        if not n:
            with lista_medidas:
                ui.label(tr('Guarda el diseño (o haz una medida) para ver aquí sus medidas y su simulación.')
                         ).classes('text-caption texto-sec')
            return
        ms = biblioteca.medidas(n)
        sim_g = biblioteca.leer_simulacion(n)
        with lista_medidas:
            if not ms and not sim_g:
                ui.label(tr('Este diseño aún no tiene simulación ni medidas.')).classes('text-caption texto-sec')
            if sim_g:
                r = sim_g[0]
                ui.checkbox(tr('Simulación ({0:g} MHz, {1})', r['f_resonancia_MHz'], r.get('precision', '')),
                            value=visibles.get('_sim', True),
                            on_change=lambda e: (visibles.__setitem__('_sim', e.value), pintar_comparacion()))
            for fichero, meta in ms:
                texto = meta.get('etiqueta') or fichero[:15]
                with ui.row().classes('w-full items-center no-wrap gap-1'):
                    ui.checkbox(f"{texto} · {meta.get('fecha', '')} · {meta.get('origen', '')}",
                                value=visibles.get(fichero, True),
                                on_change=lambda e, f=fichero: (visibles.__setitem__(f, e.value), pintar_comparacion())
                                ).classes('grow')
                    if meta.get('notas'):
                        ui.icon('notes', color='grey-7').tooltip(meta['notas'])
                    ui.button(tr('Analizar'), icon='build', on_click=lambda f=fichero, t=texto: analizar_medida(f, t)) \
                        .props('flat dense no-caps color=teal')
                    ui.button(icon='download',
                              on_click=lambda f=fichero: ui.download(os.path.join(biblioteca.carpeta(n, 'medidas'), f))
                              ).props('flat dense round').tooltip(tr('Descargar .s1p'))
        pintar_comparacion()

    def pintar_comparacion():
        cont_comparacion.clear()
        n = estado['diseno']
        if not n:
            return
        curvas = []
        sim_g = biblioteca.leer_simulacion(n)
        if sim_g and visibles.get('_sim', True):
            curvas.append((tr('Simulación'), sim_g[1]['f'], sim_g[1]['s11'], True))
        for fichero, meta in biblioteca.medidas(n):
            if not visibles.get(fichero, True):
                continue
            try:
                f, s = biblioteca.leer_medida(n, fichero)
            except Exception:
                continue
            curvas.append((meta.get('etiqueta') or fichero[:15], f, s, False))
        if not curvas:
            return
        lo, hi = banda_actual()
        fig = graficas.s11_comparada(curvas, (lo*1e6, hi*1e6))
        if sim_g:   # encuadre: la banda de la simulación (las medidas suelen ser mucho más anchas)
            fs = sim_g[1]['f']
            fig.update_xaxes(range=[fs.min()/1e6, fs.max()/1e6])
        with cont_comparacion:
            ui.plotly(T(fig)).classes('w-full h-[360px]')

    def analizar_medida(fichero, texto):
        try:
            f, s11 = biblioteca.leer_medida(estado['diseno'], fichero)
        except Exception as ex:
            ui.notify(tr('No se puede leer la medida: {0}', ex), type='negative')
            return
        mostrar_asistente(f, s11, tr('Medida «{0}»', texto))

    def recomendacion(f, s11):
        a = estado['antena']
        s = tipos.sustrato(estado['sustrato'])
        w50 = ancho_microstrip(50, s.er, s.h_linea)
        return ajuste.asistente(a, f, s11, estado['f_MHz']*1e6, ajuste.distancia_conector_a_red(a),
                                eps_eff_microstrip(s.er, s.h_linea, w50))

    def mostrar_asistente(f, s11, origen, anterior=None):
        a = estado['antena']
        if a is None:
            return
        rec = recomendacion(f, s11)
        res_asist.clear()
        with res_asist:
            if anterior is not None:
                try:
                    (fa, sa), etiqueta_a = anterior
                    ra = recomendacion(fa, sa)
                    d = rec['f_medida_MHz'] - ra['f_medida_MHz']
                    ui.label(tr('Respecto a «{0}»: resonancia {1:g} → {2:g} MHz ({3:+.1f} MHz); en el objetivo {4:g} → {5:g} dB', etiqueta_a, ra["f_medida_MHz"], rec["f_medida_MHz"], d, ra["s11_en_f_obj_dB"], rec["s11_en_f_obj_dB"])
                             ).classes('text-caption texto-violeta')
                except Exception:
                    pass
            ui.label(tr('{0}: resonancia medida {1:g} MHz ({2:+g} % respecto a {3:g} MHz), S11 mínimo {4:g} dB; en el objetivo {5:g} dB, Z = {6:g} {7:+g}j Ω', origen, rec["f_medida_MHz"], rec["desvio_%"], estado["f_MHz"], rec["s11_min_dB"], rec["s11_en_f_obj_dB"], rec["Z_en_f_obj_ohm"][0], rec["Z_en_f_obj_ohm"][1])
                     ).classes('text-caption text-weight-medium')
            for acc in rec['acciones']:
                with ui.row().classes('items-start no-wrap'):
                    ui.icon('build', color='teal')
                    ui.label(acc).classes('text-caption')
            if rec.get('redes'):
                txt = lambda c: '0 Ω' if c[0] == '0 Ω' else (tr('{0:g} nH', c[1]) if c[0] == 'L' else tr('{0:g} pF', c[1]))
                ui.label(tr('Alternativas para la red en π (valores comerciales E24):')).classes('text-caption q-mt-xs')
                for r_ in rec['redes']:
                    ui.label(tr('· Z1 = {0}, {1} = {2} → |S11| ≈ {3} dB', txt(r_["serie"]), r_["posicion"], txt(r_["derivacion"]), r_["s11_dB"])).classes('text-caption')
            if rec.get('piezas'):
                ui.label(tr('Piezas para la primera red: {0}.', '; '.join(f"{q['ref']} = {q['valor']} ({q['descripcion']}, {q['montaje']})" for q in rec['piezas']))
                         ).classes('text-caption q-mt-xs')
                ui.label(tr('Por circuito con tu medida: S11 {0:g} dB en el objetivo (con componentes ±5 %, peor caso {1:g} dB); banda a −10 dB {2}; con ±5 %, {3}. '
                            'Compra los componentes con dieléctrico C0G/NP0 (condensadores) y mide con ellos montados.',
                            rec['s11_red_dB'], rec['s11_peor_dB'],
                            tr('{0:g}–{1:g} MHz', *rec['banda_esperada_MHz']) if rec['banda_esperada_MHz'] else tr('ninguna'),
                            tr('{0:g}–{1:g} MHz', *rec['banda_peor_MHz']) if rec['banda_peor_MHz'] else tr('ninguna'))).classes('text-caption')
            lo, hi = banda_actual()
            ui.plotly(T(graficas.smith(f, s11, (lo*1e6, hi*1e6), estado['f_MHz']*1e6))).classes('w-full h-[300px]')

    def nueva_medida(f, s11, origen):
        """Guarda la medida en el diseño, la añade a la comparación y la analiza."""
        if not asegurar_guardado():
            return       # hay que confirmar antes de pisar otro diseño; la medida se pierde: avisar
        etiqueta = (etiqueta_in.value or '').strip()
        anterior = None
        previas = biblioteca.medidas(estado['diseno'])
        if previas:
            fich, meta = previas[-1]
            try:
                anterior = (biblioteca.leer_medida(estado['diseno'], fich), meta.get('etiqueta') or fich[:15])
            except Exception:
                pass
        ruta = biblioteca.guardar_medida(estado['diseno'], f, s11, origen, etiqueta, notas_medida.value or '')
        etiqueta_in.value = ''
        notas_medida.value = ''
        mostrar_medidas()
        refrescar_biblioteca()
        mostrar_asistente(f, s11, tr('Medida «{0}»', etiqueta or os.path.basename(ruta)), anterior)
        ui.notify(tr('Medida guardada en el diseño «{0}»', estado["diseno"]), type='positive')

    def bloque_importar():
        """Importar la placa del producto (.kicad_pcb) como placa anfitriona de la antena integrada (F3.6)."""
        d = tipos.integracion.importada(estado['params'])
        with ui.column().classes('w-full gap-1 q-mt-sm'):
            if d:
                ui.label(tr('Placa importada: {0} ({1:g} × {2:g} mm, girada {3}°)', d.get('nombre') or '', d['ancho'], d['alto'],
                            int(d.get('giro', 0)))).classes('text-caption text-weight-medium')
                with ui.row().classes('items-center gap-1'):
                    ui.button(tr('Girar 90°'), icon='rotate_left', on_click=lambda: girar_placa()).props('flat dense no-caps')
                    ui.button(tr('Quitar la placa importada'), icon='close', on_click=lambda: quitar_placa()).props('flat dense no-caps')
                ui.label(tr('La antena va en el borde superior de esta placa: gírala para elegir el lado.')).classes('text-caption texto-sec')
            else:
                subida_pcb = ui.upload(label=tr('Importar la placa de tu producto (.kicad_pcb)'), auto_upload=True, max_files=1) \
                    .props('accept=.kicad_pcb flat bordered').classes('w-full')
                subida_pcb.on_upload(subir_kicad)
                ui.label(tr('Abre tu placa en KiCad y rellena las zonas (B) antes de guardarla. Se usa el contorno y el cobre como masa; '
                            'el cobre que tengas en la zona de antena se avisa.')).classes('text-caption texto-sec')

    async def subir_kicad(e):
        try:
            datos = await e.file.read()          # NiceGUI 3
            nombre = e.file.name
        except AttributeError:
            datos = e.content.read()             # NiceGUI 2
            nombre = e.name
        try:
            pl = importar_kicad.leer_texto(datos.decode('utf-8-sig', errors='replace'))
        except Exception as ex:
            ui.notify(tr('No se puede importar la placa: {0}', ex), type='negative')
            return
        for aviso in pl['avisos']:
            ui.notify(aviso, type='warning')
        estado['params']['placa_importada'] = importar_kicad.a_dato(pl, os.path.splitext(nombre)[0])
        marcar_cambio()
        construir_params()
        ajustar()

    def girar_placa():
        estado['params']['placa_importada'] = importar_kicad.girar_dato(estado['params']['placa_importada'], 90)
        marcar_cambio()
        construir_params()
        ajustar()

    def quitar_placa():
        estado['params'].pop('placa_importada', None)
        marcar_cambio()
        construir_params()
        ajustar()

    def abrir_vna_web():
        """Abre la web Chirptenna VNA (CHIRPTENNA_VNA_URL; por defecto el servidor local) con el objetivo del diseño."""
        from urllib.parse import urlencode
        base = os.environ.get('CHIRPTENNA_VNA_URL', 'http://localhost:8765/')
        q = {'f': f"{estado['f_MHz']:g}"}
        lo, hi = banda_actual()
        if lo and hi:
            q['banda'] = f'{lo:g}-{hi:g}'
        if estado['diseno']:
            q['nombre'] = biblioteca.nombre_valido(estado['diseno'])
        ui.navigate.to(base + ('&' if '?' in base else '?') + urlencode(q), new_tab=True)

    def bajar_s1p_simulado():
        n = estado['diseno']
        ruta = os.path.join(biblioteca.carpeta(n, 'simulacion'), 's11_simulado.s1p') if n else ''
        if not os.path.exists(ruta):
            ui.notify(tr('Este diseño no tiene un .s1p simulado: guarda una simulación nueva.'), type='warning')
            return
        ui.download(ruta, f'{biblioteca.nombre_valido(n)}_s11_simulado.s1p')

    async def subir_s1p(e):
        try:
            datos = await e.file.read()          # NiceGUI 3
            nombre = e.file.name
        except AttributeError:
            datos = e.content.read()             # NiceGUI 2
            nombre = e.name
        subida.reset()
        try:
            f, s11 = ajuste.leer_s1p(datos.decode('utf-8', errors='replace'))
        except Exception as ex:
            ui.notify(tr('No se puede leer el .s1p: {0}', ex), type='negative')
            return
        if not len(f):
            ui.notify(tr('El .s1p no tiene datos'), type='negative')
            return
        if not etiqueta_in.value:
            etiqueta_in.value = os.path.splitext(nombre)[0]
        nueva_medida(f, s11, f'subida ({nombre})')

    # ================================================================== asistente del NanoVNA
    vna = {'cal_guiada': None, 'vivo': False, 'ultima': None}

    def _modulo_vna():
        import asistente_vna
        return asistente_vna

    async def tarea_vna(boton, funcion, *args):
        """Ejecuta una operación del NanoVNA fuera del hilo de la interfaz, con el botón en espera."""
        boton.props('loading')
        try:
            return await run.io_bound(funcion, *args)
        except Exception as ex:
            ui.notify(tr('NanoVNA: {0}', ex), type='negative', multi_line=True)
            return None
        finally:
            boton.props(remove='loading')

    async def conectar_click():
        av = _modulo_vna()
        i = await tarea_vna(btn_conectar, av.info_equipo)
        if i is None:
            info_vna.text = tr('No se ha podido conectar.')
            return
        ini, fin, pts = i['barrido']
        info_vna.text = (tr('{0} en {1} · barrido {2:g}–{3:g} MHz, {4} puntos · calibración del equipo: {5}', i['version'].split()[0] if i['version'] else 'NanoVNA', i['puerto'], ini/1e6, fin/1e6, pts, i['cal'] or '—'))
        pasos_vna.next()

    def mostrar_modo_cal():
        cont_cal_guardada.set_visibility(modo_cal.value == 0)
        cont_cal_nueva.set_visibility(modo_cal.value == 1)

    def sugerir_calibracion():
        """Rango y nombre propuestos a partir de la frecuencia del diseño."""
        av = _modulo_vna()
        lo, hi = av.rango_sugerido(estado['f_MHz']*1e6)
        cal_ini.value, cal_fin.value = round(lo/1e6, 1), round(hi/1e6, 1)
        cal_nombre.value = f"cal_{lo/1e6:.0f}_{hi/1e6:.0f}M_{time.strftime('%Y%m%d')}"

    def mostrar_info_cal():
        info_cal.text = ''
        if not sel_cal.value:
            info_cal.text = tr('No hay calibraciones guardadas: calibra ahora.')
            return
        i = _modulo_vna().info_calibracion(sel_cal.value)
        if not i:
            return
        lo, hi = banda_actual()
        dentro = i['f_ini_Hz'] <= lo*1e6 and i['f_fin_Hz'] >= hi*1e6
        info_cal.text = (tr('{0:g}–{1:g} MHz, {2} puntos, {3} · {4}', i['f_ini_Hz']/1e6, i['f_fin_Hz']/1e6, i['puntos'], ', '.join(i['estandares']).upper(), i['fecha'][:16].replace('T', ' '))
                         + ('' if dentro else tr(' · ⚠ no cubre la banda del diseño')))
        info_cal.classes(replace='text-caption ' + ('' if dentro else 'text-negative'))

    def pintar_pasos_cal():
        filas_cal.clear()
        cg = vna['cal_guiada']
        btn_cal_guardar.set_visibility(cg is not None)
        if cg is None:
            return
        textos = {'open': tr('Pon el OPEN (abierto)'), 'short': tr('Pon el SHORT (cortocircuito)'),
                  'load': tr('Pon la CARGA de 50 Ω')}
        with filas_cal:
            for paso in cg.PASOS:
                hecho = paso in cg.hechos()
                with ui.row().classes('w-full items-center no-wrap gap-2'):
                    ui.icon('check_circle' if hecho else 'radio_button_unchecked',
                            color='positive' if hecho else 'grey-6')
                    ui.label(textos[paso]).classes('text-caption grow')
                    b = ui.button(paso.upper(), icon='straighten').props(
                        f'{"flat" if hecho else ""} dense color=teal no-caps')
                    b.on_click(lambda e, p=paso, b=b: medir_estandar(p, b))

    def empezar_calibracion():
        try:
            nombre = biblioteca.nombre_valido(cal_nombre.value)
            vna['cal_guiada'] = _modulo_vna().CalibracionGuiada(nombre, float(cal_ini.value)*1e6,
                                                                float(cal_fin.value)*1e6, int(cal_pts.value))
        except Exception as ex:
            ui.notify(tr('No se puede empezar: {0}', ex), type='negative')
            return
        res_cal.text = (tr('{0:g}–{1:g} MHz, {2} puntos ({3} barridos por estándar).', cal_ini.value, cal_fin.value, int(cal_pts.value), -(-int(cal_pts.value)//101)))
        pintar_pasos_cal()

    async def medir_estandar(paso, boton):
        cg = vna['cal_guiada']
        r = await tarea_vna(boton, cg.medir, paso)
        if r is None:
            return
        bien, texto = r
        if bien:
            ui.notify(tr('{0} medido. {1}', paso.upper(), texto), type='positive')
        else:
            ui.notify(tr('{0} NO guardado: {1}', paso.upper(), texto), type='warning', multi_line=True)
        pintar_pasos_cal()

    async def guardar_calibracion():
        cg = vna['cal_guiada']
        if cg is None:
            return
        r = await tarea_vna(btn_cal_guardar, cg.terminar)
        if r is None:
            return
        nombre, errores = r
        res_cal.text = (tr('Guardada. Autocomprobación: ') +
                        ', '.join(f'{k.upper()} {v:.0e}' for k, v in errores.items()))
        import calibracion as _c
        sel_cal.options = _c.listar()
        sel_cal.value = nombre
        sel_cal.update()
        vna['cal_guiada'] = None
        pintar_pasos_cal()
        modo_cal.value = 0
        ui.notify(tr('Calibración «{0}» guardada en vna/calibraciones', nombre), type='positive')
        pasos_vna.next()

    async def verificar_click():
        if not sel_cal.value:
            ui.notify(tr('Elige o haz antes una calibración'), type='warning')
            return
        r = await tarea_vna(btn_verif, _modulo_vna().verificar, sel_cal.value)
        if r is None:
            return
        bien = r['max_dB'] < -25
        res_verif.text = (tr('|S11| con la carga: mediana {0:.1f} dB, peor {1:.1f} dB a {2:.0f} MHz · ', r['mediana_dB'], r['max_dB'], r['f_max_MHz']) + ('bien' if bien else
                          tr('revisa: ¿está la carga puesta? Si sí, el latiguillo o los conectores han cambiado: recalibra')))
        res_verif.classes(replace='text-caption ' + ('text-positive' if bien else 'text-negative'))

    def ventana_medida(ancho=0.5):
        """Intervalo de medida alrededor de la frecuencia objetivo (±ancho/2 relativo)."""
        f0 = estado['f_MHz']*1e6
        return f0*(1 - ancho/2), f0*(1 + ancho/2)

    async def medir_click():
        if not sel_cal.value:
            ui.notify(tr('Elige o haz antes una calibración'), type='warning')
            return
        r = await tarea_vna(btn_medir, _modulo_vna().medir, sel_cal.value, *ventana_medida(1.0))
        if r is not None:
            nueva_medida(r[0], r[1], tr('NanoVNA ({0})', sel_cal.value))

    async def bucle_vivo():
        av = _modulo_vna()
        while vna['vivo']:
            try:
                f, s11 = await run.io_bound(av.medir, sel_cal.value, *ventana_medida(0.5))
            except Exception as ex:
                ui.notify(tr('NanoVNA: {0}', ex), type='negative', multi_line=True)
                sw_vivo.value = False
                break
            vna['ultima'] = (f, s11)
            lo, hi = banda_actual()
            vivo_graf.update_figure(T(graficas.s11(f, s11, (lo*1e6, hi*1e6))))
            a = estado['antena']
            try:
                s = tipos.sustrato(estado['sustrato'])
                w50 = ancho_microstrip(50, s.er, s.h_linea)
                rec = ajuste.asistente(a, f, s11, estado['f_MHz']*1e6, ajuste.distancia_conector_a_red(a),
                                       eps_eff_microstrip(s.er, s.h_linea, w50))
                vivo_txt.text = (tr('{0} · resonancia {1:g} MHz ({2:+g} %) · en el objetivo {3:g} dB · ', time.strftime("%H:%M:%S"), rec["f_medida_MHz"], rec["desvio_%"], rec["s11_en_f_obj_dB"])
                                 + (rec['acciones'][0] if rec['acciones'] else ''))
            except Exception:
                db = 20*np.log10(np.abs(s11))
                vivo_txt.text = tr('{0} · S11 mínimo {1:.1f} dB a {2:.1f} MHz', time.strftime("%H:%M:%S"), db.min(), f[db.argmin()]/1e6)
            await asyncio.sleep(0.3)

    def cambiar_vivo(e):
        if e.value and not sel_cal.value:
            ui.notify(tr('Elige o haz antes una calibración'), type='warning')
            sw_vivo.value = False
            return
        vna['vivo'] = bool(e.value)
        vivo_graf.set_visibility(vna['vivo'])
        btn_guardar_vivo.set_visibility(vna['vivo'])
        if vna['vivo']:
            background_tasks.create(bucle_vivo(), name='medida_en_vivo')
        else:
            vivo_txt.text = ''

    def guardar_vivo():
        if vna['ultima'] is None:
            return
        f, s11 = vna['ultima']
        nueva_medida(f, s11, tr('NanoVNA en vivo ({0})', sel_cal.value))

    # ================================================================== serigrafía
    def lineas_serigrafia():
        """Líneas de texto de la serigrafía según lo elegido (la primera es la que más importa)."""
        s = estado['serigrafia']
        r = None
        if s.get('sim') and estado['diseno'] and not estado['sucio']:
            r = biblioteca.leer_simulacion(estado['diseno'], solo_resultado=True)
        a = estado['antena']
        return presentacion.lineas_serigrafia(s, estado['clave'], estado['f_MHz'], nombre_actual(), r,
                                              a.info if a is not None else None, bool(a is not None and a.reflector))

    def mostrar_serigrafia():
        seri_vista.clear()
        lineas = lineas_serigrafia()
        with seri_vista:
            modo = estado['serigrafia'].get('logo', 'grande')
            if modo != 'ninguno':
                ui.label(tr('[logo grande: grillo + Chirptenna]') if modo == 'grande'
                         else tr('[logo pequeño de Chirptenna]')).classes('text-caption texto-sec')
            elif not lineas:
                ui.label('(sin inscripciones)').classes('text-caption texto-sec')
            for t in lineas:
                ui.label(t).classes('text-caption')
            if estado['serigrafia'].get('sim') and not any(t.startswith('sim ') for t in lineas):
                ui.label(tr('La línea de la simulación aparece cuando el diseño está guardado, sin cambios y '
                         'simulado.')).classes('text-caption texto-aviso')

    def cambiar_serigrafia(clave_s, valor):
        if estado.get('silencio'):
            return
        estado['serigrafia'][clave_s] = valor
        marcar_cambio()
        mostrar_serigrafia()

    def cambiar_carcasa(clave_c, valor):
        if estado['silencio'] or valor is None:
            return
        estado['carcasa'][clave_c] = int(bool(valor)) if clave_c == 'abertura' else (
            valor if clave_c in ('material', 'fijacion', 'tornillo') else float(valor))
        car_ctl['tornillo'].set_enabled(estado['carcasa']['fijacion'] != 'adhesivo')
        fila_material.set_visibility(estado['carcasa']['material'] == carcasa.PERSONALIZADO)
        car_ctl['relleno'].set_visibility(estado['carcasa']['material'] != carcasa.PERSONALIZADO)
        mostrar_props_material()
        marcar_cambio()
        if tog_vista.value == 'carcasa':
            pintar_diseno()

    def mostrar_props_material():
        car_ctl_resumen.text = car_ctl_resumen_sim.text = carcasa.resumen(estado['carcasa'])
        pers = estado['carcasa']['material'] == carcasa.PERSONALIZADO
        aviso_material.set_visibility(not pers)
        er_m, tand_m = carcasa.propiedades(estado['carcasa'], estado['f_MHz']*1e6)
        prop_material.text = '' if pers else tr('A {0:g} MHz (frecuencia del diseño; la de la tabla es 2,4 GHz, el resto es una tendencia genérica): εr {1:.2f}, tanδ {2:.4f}',
                                                estado['f_MHz'], er_m, tand_m)

    mostrar_props_material()
    plastico_medido = {}

    def ir_asistente_materiales():
        pestanas.value = t_medir
        tarjeta_materiales.run_method('scrollIntoView')

    def _esperada():
        ref = plastico.REF_STUBS[mat_stub.value]
        n = int(mat_n.value)
        return ref[n - 1] if n <= len(ref) else None

    def _actualizar_asistente():
        fr4 = mat_modo.value == 'fr4'
        bloque_fr4.set_visibility(fr4)
        bloque_sin_plastico.set_visibility(not fr4)
        paso_muestra.set_visibility(not fr4)
        mat_stub.set_enabled(not fr4)
        ref = _esperada()
        if fr4:
            mat_esperada.text = tr('Con el FR4 se usan los stubs en el mismo modo (el elegido en «Resonancia»).')
            mat_aviso.text = tr('El FR4 se mide con dos o tres stubs en el mismo modo: el largo eléctrico del conector, que no se conoce, sale de la recta 1/f frente al largo.')
        else:
            mat_esperada.text = (tr('Resonancia esperada con FR4 de εr 4,5 (simulación 3D, sin conector): {0:g} MHz; con una muestra baja entre un 5 y un 40 %.', ref)
                                 if ref else tr('Ese stub no tiene ese modo dentro de lo simulado: elige otro.'))
            mat_aviso.text = ''

    for _c in (mat_modo, mat_stub, mat_n):
        _c.on_value_change(lambda e: _actualizar_asistente())
    _actualizar_asistente()

    async def subir_s11(e, destino):
        """destino: '0' (sin muestra), '1' (con muestra) o el nombre de un stub (modo FR4)."""
        try:
            datos = await e.file.read()          # NiceGUI 3
        except AttributeError:
            datos = e.content.read()             # NiceGUI 2
        try:
            f, s = ajuste.leer_s1p(datos.decode('utf-8', errors='replace'))
        except Exception as ex:
            ui.notify(tr('No se puede leer el archivo: {0}', ex), type='negative')
            return
        stub = destino if destino in plastico.STUBS else mat_stub.value
        n = int(mat_n.value)
        refs = plastico.REF_STUBS[stub]
        if n > len(refs) or not len(f):
            ui.notify(tr('Ese stub no tiene ese modo dentro de lo simulado: elige otro.'), type='warning')
            return
        if destino == '1':
            f0 = pl['f0'].value or refs[n - 1]
            r = plastico.elegir_resonancia(plastico.resonancias_stub(f, s), f0*0.8, 0.3)
        else:
            r = plastico.elegir_resonancia(plastico.resonancias_stub(f, s), refs[n - 1], 0.15)
        if r is None:
            ui.notify(tr('No se ve una resonancia (X = 0 con pendiente positiva) en el margen esperado: escribe los valores a mano o revisa el stub y el modo.'), type='warning')
            return
        if destino in plastico.STUBS:
            pl['fr4_' + destino].value = r['f_MHz']
        else:
            pl['f' + destino].value, pl['r' + destino].value = r['f_MHz'], r['R_ohm']
        ui.notify(tr('Resonancia en {0:g} MHz, R = {1:g} Ω.', r['f_MHz'], r['R_ohm']), type='positive')

    async def calcular_plastico():
        from nicegui import run
        res_plastico.clear()
        s = tipos.sustrato(estado['sustrato'])
        n = int(mat_n.value)
        btn_plastico.props('loading')
        try:                 # resuelve la sección decenas de veces (unos segundos): fuera del hilo de la interfaz
            if mat_modo.value == 'fr4':
                fs = {k: pl['fr4_' + k].value for k in plastico.STUBS if pl['fr4_' + k].value}
                r = await run.io_bound(plastico.er_fr4_stubs, fs, n)
            else:
                f0, f1, t = pl['f0'].value, pl['f1'].value, pl['t'].value
                if not f0 or not f1 or not t:
                    ui.notify(tr('Faltan las dos resonancias y el grosor.'), type='warning')
                    return
                er_sub = pl['er_fr4'].value or s.er
                w = round(materiales.ancho_microstrip(50, er_sub, s.h), 2)
                r = await run.io_bound(plastico.medir_stub, f0, f1, t, pl['r0'].value, pl['r1'].value, n, w_mm=w, h_mm=s.h, er_sustrato=er_sub,
                                       gap_mm=pl['gap'].value or 0.0, tand_sustrato=s.tand)
        finally:
            btn_plastico.props(remove='loading')
        with res_plastico:
            if not r['ok']:
                ui.label(r['motivo']).classes('text-caption texto-aviso')
                return
            if mat_modo.value == 'fr4':
                ui.label(tr('FR4 del cupón: εr = {0:g} ± {1:g} (εeff {2:g}; el conector añade unos {3:g} mm de línea eléctrica)',
                            r['er'], r['er_incertidumbre'], r['eps_eff'], r['lanzamiento_mm'])).classes('text-caption text-weight-medium')
                ui.label(tr('La simulación 3D da +3 % de εr sobre el valor cuasiestático (la malla de FDTD): no te fíes de menos de ±3 % en el valor absoluto.')).classes('text-caption texto-sec')
                estado['er_fr4_medido'] = r['er']
                pl['er_fr4'].value = r['er']
                ui.button(tr('Usar como sustrato del diseño'), icon='check', on_click=lambda e=r['er']: usar_er_fr4(e)).props('flat dense no-caps color=teal')
                return
            ui.label(tr('εr = {0:g} ± {1:g} (la resonancia baja un {2:.2f} %; la muestra lleva el {3:.0f} % de la energía)',
                        r['er'], r['er_incertidumbre'], -r['desplazamiento_pct'], 100*r['fraccion_energia_muestra'])).classes('text-caption text-weight-medium')
            if r.get('fuera_de_calibracion'):
                ui.label(tr('Fuera del rango calibrado en 3D (εr de 2 a 10, grosor de 1,5 a 4,5 mm): menos fiable.')).classes('text-caption texto-aviso')
            td = r.get('tand')
            if td is not None:
                ui.label(tr('tanδ ≈ {0:.4f} ± {1:.4f}', td, r['tand_incertidumbre']) + ('' if r.get('tand_fiable') else ' · ' + tr('no fiable: la incertidumbre es mayor que el valor'))
                         ).classes('text-caption' + ('' if r.get('tand_fiable') else ' texto-aviso'))
                ui.label(tr('La tanδ sale de la resistencia en la resonancia (unas décimas de ohmio): un NanoVNA solo la distingue si pasa de ~0,03. Con plásticos de pérdidas bajas, usa la de la literatura.')).classes('text-caption texto-sec')
            ui.label(tr('Se parte del FR4 con εr {0:g}: mide antes el FR4 de tu cupón («El FR4 del cupón») para afinarlo. Es el valor efectivo de ese trozo, no del filamento.',
                        pl['er_fr4'].value or s.er)).classes('text-caption texto-sec')
            plastico_medido.clear()
            plastico_medido.update(er=r['er'], tand=td if (td is not None and td > 0 and r.get('tand_fiable')) else carcasa.DEFECTO['tand'])
            ui.button(tr('Usar este material en la carcasa'), icon='check', on_click=usar_plastico).props('flat dense no-caps color=teal')

    btn_plastico.on_click(calcular_plastico)
    def usar_er_fr4(er):
        sel_sus.value = materiales.PERSONALIZADO
        num_er.value = round(er, 3)
        num_tand.value = num_tand.value or 0.02
        num_h.value = num_h.value or 1.6
        ui.notify(tr('Sustrato Personalizado con εr {0:g}. Vuelve a ajustar el tamaño y a simular.', er), type='positive')

    def usar_plastico():
        for k, v in (('material', carcasa.PERSONALIZADO), ('er', round(plastico_medido['er'], 3)), ('tand', round(plastico_medido['tand'], 4))):
            car_ctl[k].value = v
        ui.notify(tr('Material de la carcasa: εr {0:g}, tanδ {1:g}. Vuelve a ajustar con la carcasa.', plastico_medido['er'], plastico_medido['tand']),
                  type='positive')


    def generar_muestras():
        carpeta_m = os.path.join(DIR_SALIDAS, 'muestras_cupon_C')
        try:
            r = plastico.muestras_stl(carpeta_m, nombre_material=estado['carcasa'].get('material', 'plastico'))
        except Exception as ex:
            ui.notify(tr('No se pudieron generar las muestras: {0}', ex), type='negative', multi_line=True)
            return
        res_muestras.clear()
        with res_muestras:
            with ui.row().classes('items-center no-wrap'):
                ui.label(tr('Guardado en {0}', carpeta_m)).classes('text-caption')
                ui.button(icon='folder_open', on_click=lambda: os.startfile(carpeta_m)).props('flat round dense')
            for ruta, (fichero, texto) in zip(r['archivos'], r['lista']):
                ui.button(f'{fichero} · {texto}', icon='file_download', on_click=lambda p=ruta: ui.download(p)) \
                    .props('flat dense no-caps').classes('w-full justify-start')
            ui.label(tr('Imprime todo plano, con el mismo material y relleno que la carcasa. Mide el grosor real con un calibre y úsalo en el cálculo.')
                     ).classes('text-caption texto-aviso')

    for _k, _c in car_ctl.items():
        _c.on_value_change(lambda e, k=_k: cambiar_carcasa(k, e.value))

    def poner_carcasa(c):
        c = c or {}
        estado['carcasa'] = dict(carcasa.completar(c), simular=bool(c.get('simular')))
        estado['silencio'] = True
        try:
            for k, ctl in car_ctl.items():
                ctl.value = bool(estado['carcasa'][k]) if k == 'abertura' else estado['carcasa'][k]
            car_ctl['tornillo'].set_enabled(estado['carcasa']['fijacion'] != 'adhesivo')
            fila_material.set_visibility(estado['carcasa']['material'] == carcasa.PERSONALIZADO)
            car_ctl['relleno'].set_visibility(estado['carcasa']['material'] != carcasa.PERSONALIZADO)
            mostrar_props_material()
            chk_carcasa.value = bool(estado['carcasa'].get('simular'))
        finally:
            estado['silencio'] = False
        res_carcasa.clear()
        if tog_vista.value == 'carcasa':
            pintar_diseno()

    def generar_stl():
        a = estado['antena']
        if a is None or not asegurar_guardado():
            return
        motivo = carcasa.no_soporta(a)
        if motivo:
            ui.notify(motivo, type='warning', multi_line=True)
            return
        try:
            nombre = estado['diseno']
            rutas = carcasa.exportar_stl(a, tipos.sustrato(estado['sustrato']).h, biblioteca.carpeta(nombre, 'fabricacion'),
                                         biblioteca.nombre_valido(nombre), estado['carcasa'])
        except Exception as ex:
            ui.notify(tr('No se pudo generar la carcasa: {0}', ex), type='negative', multi_line=True)
            return
        res_carcasa.clear()
        with res_carcasa:
            ui.label(tr('Medidas exteriores: {0:g} × {1:g} × {2:g} mm', *rutas['exterior_mm'])).classes('text-caption')
            for pieza, texto in (('base', tr('Base (.stl)')), ('tapa', tr('Tapa, boca abajo (.stl)'))):
                ui.button(texto, icon='file_download', on_click=lambda p=rutas[pieza]: ui.download(p)) \
                    .props('flat dense no-caps').classes('w-full justify-start')
            if not estado['carcasa'].get('simular'):
                ui.label(tr('Antes de imprimir, simula la antena con la carcasa puesta (casilla en Simulación): un plástico de '
                            'εr ~2,8 baja la frecuencia un 3–6 %.')).classes('text-caption texto-aviso')

    btn_stl.on_click(generar_stl)

    def poner_serigrafia(s):
        estado['serigrafia'] = dict(SERIGRAFIA_DEFECTO, **(s or {}))
        logo_s = estado['serigrafia'].get('logo')
        if logo_s is True or logo_s not in LOGO_OPCIONES:      # diseños guardados con el formato antiguo (bool)
            estado['serigrafia']['logo'] = 'ninguno' if logo_s is False else 'grande'
        estado['silencio'] = True
        try:
            sel_logo.value = estado['serigrafia']['logo']
            aviso_logo.set_visibility(estado['serigrafia']['logo'] == 'ninguno')
            for clave_s, chk in chk_seri.items():
                chk.value = bool(estado['serigrafia'].get(clave_s))
            seri_libre.value = estado['serigrafia'].get('libre', '')
        finally:
            estado['silencio'] = False
        mostrar_serigrafia()

    # ================================================================== exportación
    def exportar_click():
        a = estado['antena']
        if a is None or not asegurar_guardado():
            return
        nombre = estado['diseno']
        carpeta = biblioteca.carpeta(nombre, 'fabricacion')
        try:
            titulo = tr('{0} {1} MHz', tr(tipos.CATALOGO[a.tipo].nombre).split(' (')[0], a.info.get('f_estimada_MHz'))
            modo_logo = estado['serigrafia'].get('logo', 'grande')
            r = exportar.exportar_todo(a, carpeta, nombre, titulo, etiqueta=lineas_serigrafia(),
                                       logo=None if modo_logo == 'ninguno' else modo_logo, flecha=bool(estado['serigrafia'].get('haz')))
        except Exception as ex:
            ui.notify(tr('Error al exportar: {0}', ex), type='negative', multi_line=True)
            return
        refrescar_biblioteca()
        res_export.clear()
        with res_export:
            with ui.row().classes('items-center no-wrap'):
                ui.label(tr('Guardado en {0}', carpeta)).classes('text-caption')
                ui.button(icon='folder_open', on_click=lambda: os.startfile(carpeta)).props('flat round dense')
            for clave, texto in (('gerber_zip', tr('Gerber para JLC (.zip)')), ('placa', tr('Placa de prueba KiCad (.kicad_pcb)')),
                                 ('huella', tr('Huella KiCad (.kicad_mod)')), ('dxf', tr('DXF para EasyEDA')),
                                 ('huella_integrar', tr('Huella para tu placa, con zona de exclusión (.kicad_mod)')),
                                 ('placa_ejemplo', tr('Placa de ejemplo con la huella en su esquina (.kicad_pcb)')),
                                 ('gerber_zip_reflector', tr('Reflector: Gerber para JLC (.zip)')),
                                 ('placa_reflector', tr('Reflector: placa KiCad (.kicad_pcb)')),
                                 ('dxf_reflector', tr('Reflector: DXF (chapa o placa)'))):
                if clave not in r:
                    continue
                ui.button(texto, icon='file_download', on_click=lambda r=r, c=clave: ui.download(r[c])) \
                    .props('flat dense no-caps').classes('w-full justify-start')
            if r.get('modulos'):
                # Colineal modular: las placas a fabricar (arriba, la cadena entera unida)
                ui.label(tr('Placas a fabricar (módulos que se unen por el canto):')).classes('text-caption texto-sec q-mt-sm')
                for m in r['modulos']:
                    nombre_m = tr('placa de inicio (con el conector)') if m['nombre'] == 'inicio' else tr('módulo')
                    for clave, texto in (('gerber_zip', tr('{0} × {1}: Gerber para JLC (.zip)', m['cantidad'], nombre_m)),
                                         ('placa', tr('{0}: placa KiCad (.kicad_pcb)', nombre_m))):
                        ui.button(texto, icon='file_download', on_click=lambda rr=m['rutas'], c=clave: ui.download(rr[c])) \
                            .props('flat dense no-caps').classes('w-full justify-start')
            s = r.get('serigrafia') or {}
            if s.get('logo_forma') == 'texto':
                ui.label(tr('Serigrafía: no cabe el grillo; va la palabra «Chirptenna»')).classes('text-caption texto-aviso')
            elif s.get('logo_mm'):
                forma = 'solo el grillo' if s.get('logo_forma') == 'icono' else 'grillo + nombre'
                ui.label(tr('Serigrafía: logo de {0:g} mm ({1})', s['logo_mm'], forma)).classes('text-caption')
            else:
                ui.label(tr('Serigrafía sin logo. Si compartes la placa, menciona Chirptenna. ¡Gracias!')) \
                    .classes('text-caption texto-violeta')
            if s.get('quitadas'):
                ui.label(tr('No caben en la serigrafía: ') + ' · '.join(s['quitadas'])).classes('text-caption texto-aviso')
            if r['drc']:
                ui.label(tr('DRC de KiCad: {0} infracciones', len(r["drc"]))).classes('text-caption text-negative')
                for t, sev, d in r['drc'][:5]:
                    ui.label(f'· {t}: {d}').classes('text-caption')
            else:
                ui.label(tr('DRC de KiCad sin errores')).classes('text-caption text-positive')
        ui.notify(tr('Exportado en el diseño «{0}»', nombre), type='positive')

    def informe_click():
        """F4.5: informe PDF del diseño (con su simulación guardada, si la hay)."""
        a = estado['antena']
        if a is None or not asegurar_guardado():
            return
        nombre = estado['diseno']
        try:
            sim_guardada = biblioteca.leer_simulacion(nombre)
            r_, d_ = sim_guardada if sim_guardada else (None, None)
            ruta = os.path.join(biblioteca.carpeta(nombre, 'fabricacion'), f'{biblioteca.nombre_valido(nombre)}_informe.pdf')
            os.makedirs(os.path.dirname(ruta), exist_ok=True)
            lo, hi = banda_actual()
            informe.generar(ruta, a, nombre, estado['clave'], dict(estado['params']), estado['sustrato'], estado['f_MHz'], (lo, hi), r_, d_)
        except Exception as ex:
            ui.notify(tr('No se pudo crear el informe: {0}', ex), type='negative', multi_line=True)
            return
        ui.notify(tr('Informe guardado en {0}', ruta), type='positive')
        ui.download(ruta)

    # ================================================================== eventos
    btn_informe.on_click(informe_click)
    sel_tipo.on_value_change(cambiar_tipo)
    banda.on_value_change(cambiar_banda)
    f_in.on_value_change(cambiar_f)
    bw_in.on_value_change(cambiar_bw)
    btn_bw.on_click(ampliar_bw)
    btn_sim.on_click(simular_click)
    def cambiar_sustrato():
        """Aplica el sustrato elegido o el personalizado (si los campos no valen, avisa y deja el anterior)."""
        if estado.get('silencio'):
            return
        fila_pers.set_visibility(sel_sus.value == materiales.PERSONALIZADO)
        if sel_sus.value == materiales.PERSONALIZADO:
            try:
                nombre = materiales.nombre_personalizado(num_er.value, num_tand.value, num_h.value)
            except (ValueError, TypeError) as ex:
                ui.notify(tr('Sustrato personalizado no válido: {0}', ex), type='warning')
                return
        else:
            nombre = sel_sus.value
        if nombre == estado['sustrato']:
            return
        estado.update(sustrato=nombre)
        marcar_cambio()
        regenerar()
    sel_sus.on_value_change(lambda e: cambiar_sustrato())
    for _n in (num_er, num_tand, num_h):
        _n.on_value_change(lambda e: cambiar_sustrato())
    sel_reg.on_value_change(lambda e: None if estado.get('silencio') else
                            (estado.update(reglas=e.value), marcar_cambio(), mostrar_drc()))
    btn_ajustar.on_click(lambda: (marcar_cambio(), ajustar()))
    btn_export.on_click(exportar_click)
    for _clave_s, _chk in chk_seri.items():
        _chk.on_value_change(lambda e, c=_clave_s: cambiar_serigrafia(c, bool(e.value)))
    seri_libre.on_value_change(lambda e: cambiar_serigrafia('libre', e.value or ''))

    def cambiar_logo(e):
        if estado.get('silencio') or e.value is None:
            return
        aviso_logo.set_visibility(e.value == 'ninguno')
        if e.value == 'ninguno':
            ui.notify(tr(AVISO_SIN_LOGO), type='info', multi_line=True, timeout=9000)
        cambiar_serigrafia('logo', e.value)
    sel_logo.on_value_change(cambiar_logo)
    btn_guardar.on_click(lambda: guardar_diseno())
    nombre_in.on('keydown.enter', lambda: guardar_diseno())
    subida.on_upload(subir_s1p)
    btn_medir.on_click(medir_click)
    btn_conectar.on_click(conectar_click)
    modo_cal.on_value_change(lambda e: mostrar_modo_cal())
    sel_cal.on_value_change(lambda e: mostrar_info_cal())
    btn_cal_empezar.on_click(empezar_calibracion)
    btn_cal_guardar.on_click(guardar_calibracion)
    btn_verif.on_click(verificar_click)
    sw_vivo.on_value_change(cambiar_vivo)
    btn_guardar_vivo.on_click(guardar_vivo)
    pestanas.on_value_change(lambda e: (sugerir_calibracion(), mostrar_info_cal()) if e.value == 'Medir' else None)

    def al_entrar_en_diseno(e):
        # Plotly no se inicializa si la figura se pone con la pestaña oculta (el programa arranca en la galería):
        # se vuelve a enviar al entrar
        if e.value == 'Diseño' and estado.get('antena') is not None:
            pintar_diseno()
    pestanas.on_value_change(al_entrar_en_diseno)
    tog_vista.on_value_change(lambda e: pintar_diseno())
    tog_vcar.on_value_change(lambda e: pintar_diseno())
    chk_expl.on_value_change(lambda e: pintar_diseno())
    btn_abrir.on_click(lambda: (n := seleccionado()) and abrir_diseno(n))
    btn_carpeta.on_click(lambda: (n := seleccionado()) and os.startfile(biblioteca.carpeta(n)))
    btn_renombrar.on_click(renombrar_click)
    btn_archivar.on_click(archivar_click)
    btn_notas.on_click(guardar_notas)
    tabla_bib.on('rowDblclick', lambda e: abrir_diseno(e.args[1]['nombre']))

    mostrar_rango()
    construir_params()
    ajustar()
    estado['sucio'] = False
    actualizar_cabecera()
    refrescar_biblioteca()
    mostrar_medidas()
    ui.timer(0.05, aplicar_tema, once=True)    # en «auto» pregunta al navegador si el sistema está en oscuro
    ui.context.client.on_disconnect(lambda: vna.update(vivo=False))   # no seguir midiendo sin nadie delante
    mostrar_modo_cal()
    pintar_pasos_cal()
    sugerir_calibracion()
    mostrar_info_cal()
    # Parámetros de la URL: abrir un diseño y una pestaña concretos
    if diseno and biblioteca.existe(diseno):
        abrir_diseno(diseno, avisar=False)          # abre en la pestaña Diseño
    if pestana in PESTANAS_URL:
        pestanas.value = (t_gal, t_diseno, t_sim, t_fab, t_medir, t_bib)[PESTANAS_URL.index(pestana)]


if __name__ in {'__main__', '__mp_main__'}:
    # CHIRPTENNA_ABRIR=1 (lo pone iniciar.bat) abre el navegador al arrancar.
    # Solo se escucha en este ordenador: NiceGUI usa 0.0.0.0 por defecto y cualquiera en la misma red podría
    # simular, escribir archivos o usar el NanoVNA. CHIRPTENNA_HOST=0.0.0.0 lo abre a la red a propósito.
    # Opciones: --puerto N (por defecto 8080) y --disenos <carpeta> (otra biblioteca, p. ej. para pruebas o capturas)
    import argparse
    _ap = argparse.ArgumentParser(description='Interfaz de Chirptenna')
    _ap.add_argument('--puerto', type=int, default=int(os.environ.get('CHIRPTENNA_PUERTO', 8080)))
    _ap.add_argument('--disenos', default='', help='carpeta de la biblioteca de diseños')
    _args, _ = _ap.parse_known_args()
    if _args.disenos:
        os.environ['CHIRPTENNA_DISENOS'] = os.path.abspath(_args.disenos)
    ui.run(title='Chirptenna', host=os.environ.get('CHIRPTENNA_HOST', '127.0.0.1'), port=_args.puerto, reload=False,
           show=os.environ.get('CHIRPTENNA_ABRIR') == '1', favicon=LOGO if os.path.exists(LOGO) else '📡',
           dark=False)
