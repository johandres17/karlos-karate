from __future__ import annotations

import ast
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt, qInstallMessageHandler
from PySide6.QtWidgets import QApplication, QComboBox, QLineEdit, QLabel

from karlos_core.utils.config_loader import load_config
from karlos_core.views.theme import Palette, build_global_qss, configurar_fuente

VISTAS = Path(__file__).resolve().parents[1] / 'views'
SUPERFICIES = ('bg_root', 'surface_1', 'surface_2', 'surface_3', 'dialog_fill', 'tooltip_fill')
USOS_TEXTO = {nombre: SUPERFICIES for nombre in ('text_primary', 'text_secondary', 'text_tertiary')}
USOS_TEXTO['text_on_accent'] = ('accent', 'accent_hover', 'accent_pressed')
USOS_TEXTO['text_disabled'] = SUPERFICIES


def _luminancia(valor):
    canales = [int(valor[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    canales = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in canales]
    return sum(c * peso for c, peso in zip(canales, (0.2126, 0.7152, 0.0722)))


@pytest.mark.parametrize('texto,fondo', [(t, f) for t, fondos in USOS_TEXTO.items() for f in fondos])
def test_contraste_de_cada_token_en_sus_superficies(texto, fondo):
    p = Palette()
    claro, oscuro = sorted((_luminancia(getattr(p, texto)), _luminancia(getattr(p, fondo))), reverse=True)
    ratio = (claro + 0.05) / (oscuro + 0.05)
    minimo = 1 if texto == 'text_disabled' else 7 if texto == 'text_secondary' else 4.6
    assert ratio >= minimo


def test_los_estilos_locales_no_vuelven_a_crecer():
    llamadas = []
    for ruta in VISTAS.glob('*.py'):
        llamadas.extend(n for n in ast.walk(ast.parse(ruta.read_text()))
                        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                        and n.func.attr == 'setStyleSheet')
    assert len(llamadas) <= 48


def test_qt_acepta_la_hoja_global_completa():
    app = QApplication.instance()
    mensajes = []
    anterior = qInstallMessageHandler(lambda tipo, contexto, texto: mensajes.append(texto))
    css_anterior = app.styleSheet()
    try:
        app.setStyleSheet(build_global_qss(Palette()))
        app.processEvents()
    finally:
        app.setStyleSheet(css_anterior)
        qInstallMessageHandler(anterior)
    assert not [m for m in mensajes if 'parse' in m.lower()]


def test_cabecera_unica_encima_del_panel_y_misma_altura_del_hub():
    from karlos_core.views.componentes import BarraCabecera
    from karlos_core.views.main_window import MainWindow
    app = QApplication.instance()
    configurar_fuente(app)
    config, meta = load_config('karate')
    ventana = MainWindow(config, meta)
    ventana.aplicar_modo(True)
    ventana.navigate_to_workspace()
    ventana.show()
    ventana.tech_dock.show()
    app.processEvents()
    cab = ventana._brand_bar
    assert isinstance(cab, BarraCabecera)
    assert isinstance(ventana.project_hub.findChild(BarraCabecera), BarraCabecera)
    assert cab.height() == 44
    assert abs(cab.width() - ventana.width()) <= 2
    assert cab.mapTo(ventana, QPoint(0, cab.height())).y() <= ventana.tech_dock.mapTo(ventana, QPoint()).y()
    assert ventana._subtitle_lbl.height() == 24
    ventana.close()


def test_marcas_no_recortan_y_ceden_etiquetas_en_orden():
    from karlos_core.views.video_panel import VideoPanelView
    config, _ = load_config('karate')
    app = QApplication.instance()
    anterior = app.styleSheet()
    app.setStyleSheet(build_global_qss(Palette()))
    try:
        panel = VideoPanelView(config.colors, config.video)
        panel.aplicar_modo(True)
        panel.lbl_fight.setText('')
        panel.lbl_marks.setText('f351 → …')
        panel.set_pass_label(1, 'AKA')
        panel.show()
        for ancho in (1450, 1150, 950, 850):
            panel.resize(ancho, 760)
            app.processEvents()
            panel._ajustar_volumen()
            for nombre in panel._TECLAS:
                boton = getattr(panel, nombre)
                assert boton.width() >= boton.sizeHint().width()
                assert panel._transporte.rect().contains(boton.geometry())
                assert boton.toolTip()
            assert panel._fight_timer.isVisible()
            assert panel._live_stats.isVisible()
            if panel.lbl_pass.isHidden():
                assert panel._volumen_flotante
            if panel.lbl_info.isHidden():
                assert panel.lbl_pass.isHidden()
                assert panel._fight_timer.toolTip() == panel.lbl_info.text()
        panel.close()
    finally:
        app.setStyleSheet(anterior)


def test_campos_comparten_componentes_y_tab_ordenado():
    from karlos_core.views.bout_info_popup import BoutInfoPopup
    config, _ = load_config('karate')
    dialogo = BoutInfoPopup(parent=None)
    controles = dialogo.findChildren(QLineEdit) + dialogo.findChildren(QComboBox)
    assert controles
    assert all(w.minimumHeight() >= 28 for w in controles)
    labels = dialogo.findChildren(QLabel, 'etiquetaCampo')
    assert labels
    assert all(label.buddy() is not None for label in labels)
    siguiente = dialogo._inputs['competition_name'].nextInFocusChain()
    while siguiente.focusPolicy() == Qt.NoFocus:
        siguiente = siguiente.nextInFocusChain()
    assert siguiente is dialogo._combos['event_phase']
    dialogo.close()


def test_el_tema_no_declara_textos_menores_de_once_pixeles():
    import re
    css = build_global_qss(Palette())
    tamanos = [float(n) for n in re.findall(r'font-size:\s*([0-9.]+)px', css)]
    assert tamanos and min(tamanos) >= 11


@pytest.mark.parametrize('atleta', [None, 'AKA'])
def test_la_actualizacion_en_bloque_del_log_conserva_orden_y_recuentos(atleta):
    from karlos_core.models.annotation import Annotation
    from karlos_core.views.log_compacto import LogCompacto, DATOS
    config, _ = load_config('karate')
    registro = LogCompacto(config.colors)
    filas = [Annotation('AKA' if i % 2 else 'AO', 'ATTACK', '', str(i), f_start=i * 10) for i in range(2000)]
    registro.set_registros(filas, 30, atleta)
    esperados = [i for i in range(1999, -1, -1) if atleta is None or filas[i].athlete == atleta]
    assert registro._lista.count() == len(esperados)
    for posicion, indice in enumerate(esperados):
        item = registro._lista.item(posicion)
        assert item.data(Qt.UserRole) == indice
        assert item.data(DATOS)['technique'] == str(indice)
    assert '2000' in registro._cuenta.text()
    assert registro._lista.updatesEnabled()
    registro.close()
