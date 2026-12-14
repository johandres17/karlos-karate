from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QFont, QFontInfo, QFontMetricsF
from PySide6.QtWidgets import QApplication, QToolButton

from karlos_core.utils.config_loader import load_config
from karlos_core.views.theme import Palette, Typography, build_global_qss, configurar_fuente
from karlos_core.views.video_panel import VideoPanelView


@pytest.fixture
def panel():
    app = QApplication.instance() or QApplication([])
    configurar_fuente(app)
    config, _ = load_config('karate')
    widget = VideoPanelView(config.colors, config.video)
    widget.aplicar_modo(True)
    widget.update_info_label(90, 300, 30)
    widget.update_live_stats(11, 80, 91, 3)
    widget.show()
    app.processEvents()
    yield widget
    widget.close()
    widget.deleteLater()


def _cifras_iguales(fuente):
    assert QFontInfo(fuente).family() == Typography.interfaz().family()
    assert fuente.featureValue(QFont.Tag('tnum')) == 1
    metricas = QFontMetricsF(fuente)
    anchos = [metricas.horizontalAdvance(str(i) * 4) for i in range(10)]
    assert max(anchos) - min(anchos) < 0.01


def test_reloj_info_y_marcador_conservan_tnum_tras_aplicar_qss(panel):
    app = QApplication.instance()
    anterior = app.styleSheet()
    try:
        app.setStyleSheet(build_global_qss(Palette()))
        for etiqueta in (panel._fight_timer, panel.lbl_info, panel._live_stats):
            etiqueta.ensurePolished()
            _cifras_iguales(etiqueta.font())
            assert 'font-family' not in etiqueta.styleSheet()
        assert 'font-family' not in app.styleSheet()
    finally:
        app.setStyleSheet(anterior)


def test_los_tiempos_del_log_pintan_cifras_tabulares(panel):
    from karlos_core.views.log_compacto import LogCompacto
    log = LogCompacto(panel._colors)
    log.ensurePolished()
    _cifras_iguales(log._lista.font())
    _cifras_iguales(log._lista.itemDelegate()._tiempo)
    log.deleteLater()


def test_el_contorno_pendiente_queda_fuera_de_la_imagen(panel):
    import numpy as np
    from PySide6.QtCore import QRectF
    panel.resize(1280, 900)
    QApplication.processEvents()
    imagen = np.full((360, 640, 3), (40, 100, 160), dtype=np.uint8)
    panel.update_frame_display(imagen)
    origen = panel.display.mapTo(panel._video_container, QPoint())
    caja = QRectF(origen + panel.display._origen.toPoint(), panel.display._imagen.deviceIndependentSize()).toAlignedRect()
    limpio = panel._video_container.grab().toImage().copy(caja)
    for atleta in ('AKA', 'AO'):
        panel.set_hud_state(True, atleta, 40)
        QApplication.processEvents()
        assert panel._borde_video.isVisible()
        borde = panel._borde_video.geometry()
        assert borde.adjusted(2, 2, -2, -2).contains(caja)
        con_borde = panel._video_container.grab().toImage().copy(caja)
        for zona in (QRect(14, 0, caja.width() - 28, caja.height()),
                     QRect(0, 14, caja.width(), caja.height() - 28)):
            assert con_borde.copy(zona) == limpio.copy(zona)
    panel.set_hud_state(False, 'AKA', 0)
    assert not panel._borde_video.isVisible()


def test_scrubber_sin_regla_con_dos_tiempos_y_cursor_redondo(panel):
    from PySide6.QtTest import QTest
    assert panel.timeline.height() == Palette().overview_height
    assert panel.timeline.regla.transcurrido.text() == '0:00'
    assert panel.timeline.regla.total.text() == '0:00'
    panel.timeline.set_data([], 300)
    panel.timeline.set_position(90)
    assert panel.timeline.regla.transcurrido.text() == '0:03'
    assert panel.timeline.regla.total.text() == '0:10'
    panel.timeline.enterEvent(__import__('PySide6.QtGui', fromlist=['QEnterEvent']).QEnterEvent(
        __import__('PySide6.QtCore', fromlist=['QPointF']).QPointF(),
        __import__('PySide6.QtCore', fromlist=['QPointF']).QPointF(),
        __import__('PySide6.QtCore', fromlist=['QPointF']).QPointF()))
    assert panel.timeline._radio == 7
    QTest.mouseRelease(panel.timeline, Qt.LeftButton)


def test_las_pistas_se_alinean_con_el_video_al_redimensionar(panel):
    import numpy as np
    for ancho, alto in ((1280, 900), (1100, 700)):
        panel.resize(ancho, alto)
        QApplication.processEvents()
        panel.update_frame_display(np.zeros((360, 640, 3), dtype=np.uint8))
        origen = panel.display.mapTo(panel, QPoint()).x() + panel.display._origen.x()
        pista = panel.timeline.mapTo(panel, QPoint()).x() + panel.timeline._x(0)
        assert abs(origen - pista) <= 1
        alto_imagen = panel.display._imagen.deviceIndependentSize().height()
        assert abs(panel.display._origen.y() - (panel.display.height() - alto_imagen) / 2) <= 1
        assert panel._transporte.geometry().bottom() == panel.height() - 1


def test_la_fila_cede_el_volumen_antes_que_las_marcas(panel):
    panel.lbl_fight.setText('')
    panel.lbl_marks.setText('')
    panel.resize(panel._ctrl.minimumSize().width() - 40, 720)
    QApplication.processEvents()
    panel._ajustar_volumen()
    botones = [getattr(panel, nombre) for nombre in panel._TECLAS]
    assert all(b.isVisible() and b.height() == 30 for b in botones)
    assert all(panel._transporte.rect().contains(b.geometry()) for b in botones)
    assert panel._volumen_flotante
    assert panel.sld_volume.isHidden()
    panel.resize(1500, 900)
    QApplication.processEvents()
    panel._ajustar_volumen()
    assert not panel._volumen_flotante
    assert panel.sld_volume.isVisible()


def test_los_dos_modos_tienen_la_misma_altura_de_scrubber(panel):
    for activo in (True, False):
        panel.set_modo_fases(activo)
        assert panel.timeline.height() == Palette().overview_height


def test_los_controles_y_el_tema_son_planos(panel):
    css = build_global_qss(Palette()) + panel._transporte.styleSheet()
    assert 'gradient' not in css
    assert 'border-top-color' not in css
    assert 'border-bottom-color' not in css
    assert panel._transporte.height() == 48
    assert panel.btn_play.width() == panel.btn_play.height() == 36


def test_view_conserva_las_acciones_en_el_menu_y_el_dock_sin_titulo(monkeypatch, panel):
    import sys
    from karlos_core.views.main_window import MainWindow
    monkeypatch.setattr(sys, 'platform', 'linux')
    config, meta = load_config('karate')
    ventana = MainWindow(config, meta)
    ventana.show()
    QApplication.processEvents()
    assert ventana.menuBar().isHidden()
    assert isinstance(ventana._mas, QToolButton)
    assert ventana._mas.menu() is ventana._view_menu
    assert ventana.tech_dock.toggleViewAction() in ventana._view_menu.actions()
    assert ventana.tech_dock.titleBarWidget() is not None
    assert ventana._desacoplar in ventana._view_menu.actions()
    ventana._desacoplar.trigger()
    assert ventana.tech_dock.isFloating()
    ventana._desacoplar.trigger()
    assert not ventana.tech_dock.isFloating()
    for area in (Qt.LeftDockWidgetArea, Qt.TopDockWidgetArea, Qt.BottomDockWidgetArea, Qt.RightDockWidgetArea):
        ventana._posiciones_dock[area].trigger()
        assert ventana.dockWidgetArea(ventana.tech_dock) == area
        assert ventana._posiciones_dock[area].isChecked()
    ventana.close()
