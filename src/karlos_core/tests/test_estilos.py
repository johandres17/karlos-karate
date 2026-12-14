from __future__ import annotations

import io
import pathlib
import tokenize

import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[1]
KARATE = RAIZ.parent / "karlos_karate"
SALIDAS = RAIZ.parent / "karlos_salidas"


def _literales_sin_f(ruta: pathlib.Path):
    src = ruta.read_text(encoding="utf-8")
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type != tokenize.STRING:
            continue
        crudo = tok.string
        resto = crudo.lstrip("rbufRBUF")
        pref = crudo[:len(crudo) - len(resto)].lower()
        if "f" in pref:
            continue
        yield tok.start[0], crudo


@pytest.mark.parametrize("ruta", sorted(
    p for raiz in (RAIZ, KARATE, SALIDAS) for p in raiz.rglob("*.py") if "tests" not in p.parts))
def test_ningun_literal_sin_f_lleva_llaves_dobles_de_css(ruta):
    malos = []
    for linea, crudo in _literales_sin_f(ruta):
        if '"""' in crudo or "'''" in crudo:
            continue
        if ("}}" in crudo or "{{" in crudo) and (";" in crudo or "px" in crudo):
            malos.append(f"{ruta.name}:{linea}  {crudo.strip()[:70]}")
    assert not malos


def test_las_hojas_de_estilo_del_anotador_se_leen(qt_app=None):
    from PySide6.QtCore import qInstallMessageHandler
    from PySide6.QtWidgets import QApplication, QPushButton, QWidget
    QApplication.instance() or QApplication([])
    from karlos_core.utils.config_loader import load_config
    from karlos_core.views.main_window import MainWindow
    cfg, _ = load_config("karate")
    w = MainWindow(cfg, {"id": "karate", "name": "Karate"})
    rotas = []
    for hijo in w.findChildren(QWidget):
        css = hijo.styleSheet()
        if not css:
            continue
        avisos: list[str] = []
        qInstallMessageHandler(lambda t, c, m: avisos.append(m))
        sonda = QPushButton()
        sonda.setStyleSheet(css)
        sonda.ensurePolished()
        qInstallMessageHandler(None)
        if any("Could not parse" in a for a in avisos):
            rotas.append(f"{type(hijo).__name__}: {css[:70]}")
    assert not rotas


def test_las_vistas_solo_usan_colores_y_familias_del_tema():
    import re
    for ruta in (RAIZ / "views").glob("*.py"):
        if ruta.name == "theme.py":
            continue
        fuente = ruta.read_text(encoding="utf-8")
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b", fuente)
        assert "font-family" not in fuente
        assert "Inter" not in fuente


def test_la_aplicacion_usa_la_tipografia_incluida():
    from PySide6.QtGui import QFontInfo
    from PySide6.QtWidgets import QApplication
    from karlos_core.views.theme import FAMILIA_INTERFAZ, configurar_fuente
    app = QApplication.instance() or QApplication([])
    anterior = app.font()
    try:
        configurar_fuente(app)
        assert QFontInfo(app.font()).family() == FAMILIA_INTERFAZ
    finally:
        app.setFont(anterior)


def test_las_cifras_tienen_ancho_fijo():
    from PySide6.QtGui import QFontInfo, QFontMetricsF
    from PySide6.QtWidgets import QApplication
    from karlos_core.views.theme import FAMILIA_INTERFAZ, Typography
    QApplication.instance() or QApplication([])
    fuente = Typography.numerica()
    assert QFontInfo(fuente).family() == FAMILIA_INTERFAZ
    medida = QFontMetricsF(fuente)
    assert medida.horizontalAdvance("1111") == medida.horizontalAdvance("0000")


def test_la_tipografia_incluida_lleva_su_licencia():
    from karlos_core.utils.resource_path import resource_path
    carpeta = resource_path("karlos_core", "resources", "fonts")
    assert sorted(p.name for p in carpeta.glob("*.ttf")) == [
        "Inter-Medium.ttf", "Inter-Regular.ttf", "Inter-SemiBold.ttf"]
    assert "SIL Open Font License" in (carpeta / "Inter-OFL.txt").read_text(encoding="utf-8")


@pytest.mark.parametrize("deporte", ["karate", "taekwondo", "box", "kickboxing"])
def test_los_cuatro_deportes_comparten_los_tokens_visuales(deporte):
    from karlos_core.utils.config_loader import load_config
    from karlos_core.views.theme import Palette
    config, _ = load_config(deporte)
    p = Palette()
    assert (config.colors.background, config.colors.aka, config.colors.ao, config.colors.accent) == (
        p.bg_root, p.aka, p.ao, p.accent)


def test_el_inicio_conserva_el_marco_entre_los_dos_pasos():
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QDialog
    from karlos_core.utils.config_loader import load_config
    from karlos_core.views.dialogo_analisis import DialogoAnalisis, COMPLETO
    from karlos_core.views.dialogo_deporte import DialogoDeporte
    from karlos_core.views.inicio_comun import MarcoInicio
    colors = load_config("karate")[0].colors
    marco = MarcoInicio()
    deporte = DialogoDeporte(colors)
    deporte._marco = marco
    QTimer.singleShot(0, lambda: deporte._elegir("karate"))
    assert deporte.exec() == QDialog.Accepted
    identificador = marco.ventana.winId()
    analisis = DialogoAnalisis(colors)
    analisis._marco = marco
    QTimer.singleShot(0, lambda: analisis._elegir(COMPLETO))
    assert analisis.exec() == QDialog.Accepted
    assert marco.ventana.winId() == identificador
    assert deporte.window() is analisis.window() is marco.ventana
    marco.cerrar()


def test_los_iconos_de_las_vistas_existen_en_phosphor():
    import re
    import qtawesome as qta
    for ruta in (RAIZ / "views").glob("*.py"):
        fuente = ruta.read_text(encoding="utf-8")
        assert not re.search(r"fa[56][sr]?\.", fuente)
        for nombre in re.findall(r'ph\.[a-z-]+', fuente):
            assert not qta.icon(nombre).isNull()


def test_todos_los_tokens_referenciados_en_css_existen():
    import re
    from karlos_core.views.theme import Palette
    for ruta in (RAIZ / "views").glob("*.py"):
        fuente = ruta.read_text(encoding="utf-8")
        for nombre in re.findall(r"\{(?:p|_p|self\._p)\.(\w+)", fuente):
            assert hasattr(Palette(), nombre)


def test_los_botones_de_fotograma_usan_la_senal_existente():
    from karlos_core.utils.config_loader import load_config
    from karlos_core.views.video_panel import VideoPanelView
    config, _ = load_config("karate")
    panel = VideoPanelView(config.colors, config.video)
    pasos = []
    panel.step_requested.connect(pasos.append)
    panel.btn_anterior.click()
    panel.btn_siguiente.click()
    assert pasos == [-1, 1]


def test_los_chevrones_se_generan_en_temporal_a_doce_pixeles():
    import tempfile
    from PySide6.QtGui import QImage
    from karlos_core.views import theme
    theme.flechas_qss()
    carpeta = pathlib.Path(theme._flechas_temporales.path()).resolve()
    assert carpeta.is_relative_to(pathlib.Path(tempfile.gettempdir()).resolve())
    for nombre in ('down', 'up'):
        imagen = QImage(str(carpeta / f'{nombre}.png'))
        assert (imagen.width(), imagen.height()) == (12, 12)
        assert imagen.hasAlphaChannel()


def test_nada_se_dibuja_encima_de_la_imagen_del_video():
    import numpy as np
    from PySide6.QtWidgets import QWidget
    from karlos_core.utils.config_loader import load_config
    from karlos_core.views.video_panel import VideoPanelView
    config, _ = load_config('karate')
    panel = VideoPanelView(config.colors, config.video)
    panel.resize(1280, 900)
    textos = {False: 'F:90/300  3.000s  30.0FPS', True: 'f90  ·  0:03.0'}
    for pro in (False, True):
        panel.aplicar_modo(pro)
        imagen = np.random.default_rng(42).integers(0, 256, (360, 640, 3), dtype=np.uint8)
        original = imagen.copy()
        panel.set_hud_state(False, 'AKA', 0)
        panel.update_frame_display(imagen)
        pixeles = panel.display.pixmap().toImage()
        for atleta in ('AKA', 'AO'):
            panel.set_hud_state(True, atleta, 40)
            panel.update_frame_display(imagen, 90)
            assert np.array_equal(imagen, original)
            assert panel.display.pixmap().toImage() == pixeles
        panel.set_hud_state(False, 'AKA', 0)
        panel.update_info_label(90, 300, 30)
        assert panel.display.findChildren(QWidget) == []
        assert panel.lbl_info.text() == textos[pro]
        assert panel.display.pixmap().height() > 0


def test_la_regla_busca_con_la_misma_escala_que_los_clips():
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from karlos_core.views.timeline_overlay import TimelineOverlay, ReglaTimeline
    timeline = TimelineOverlay()
    timeline.set_data([], 1000)
    timeline.resize(1008, 22)
    regla = ReglaTimeline(timeline)
    regla.resize(timeline.width(), 22)
    pedidos = []
    timeline.seek_requested.connect(pedidos.append)
    for frame in (0, 200, 411, 999):
        QTest.mouseClick(regla, Qt.LeftButton, pos=QPoint(round(timeline._x(frame)), 8))
    assert pedidos == [0, 200, 411, 999]
    assert not timeline._arrastrando


def test_datos_del_combate_tiene_un_solo_scroll_hasta_el_ultimo_campo():
    from PySide6.QtWidgets import QApplication, QScrollArea
    from karlos_core.views.bout_info_popup import BoutInfoPopup
    dialogo = BoutInfoPopup()
    dialogo.show()
    QApplication.processEvents()
    scrolls = dialogo.findChildren(QScrollArea)
    assert len(scrolls) == 1
    scroll = scrolls[0]
    campo = dialogo._inputs['analysis_date']
    scroll.ensureWidgetVisible(campo)
    QApplication.processEvents()
    assert scroll.viewport().rect().contains(campo.mapTo(scroll.viewport(), campo.rect().center()))
    dialogo.close()


def test_la_duracion_es_cero_bajo_la_suite():
    from karlos_core.views.animaciones import duracion
    assert [duracion(ms) for ms in (90, 120, 130, 140)] == [0, 0, 0, 0]


def test_el_pintado_plano_conserva_las_opacidades_del_reproductor():
    from karlos_core.views.theme import TintaTiempo
    tinta = TintaTiempo()
    assert 'halo' not in tinta.colores
    assert tinta.plumas['principal'].widthF() == 1
    assert tinta.pinceles['ventana'].color().alphaF() == pytest.approx(0.06, abs=0.005)
    assert tinta.pinceles['pendiente'].color().alphaF() == pytest.approx(0.18, abs=0.005)
    assert tinta.rellenos['aka'].color().alphaF() == pytest.approx(0.85, abs=0.005)
