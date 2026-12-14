from __future__ import annotations

import os
import tempfile

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QLabel

from karlos_core import identidad
from karlos_core.utils import recientes
from karlos_core.utils.config_loader import load_config
from karlos_core.utils.i18n import I18n


@pytest.fixture(autouse=True)
def qt():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])


def _inicio():
    from karlos_core.views.dialogo_analisis import DialogoAnalisis
    cfg, _ = load_config("karate")
    return DialogoAnalisis(cfg.colors)


def test_con_varios_deportes_se_pregunta_el_deporte():
    from karlos_core import catalogo
    assert len(catalogo.registrados()) == 4


class TestElPrograma:
    def test_la_pantalla_dice_su_nombre_su_version_y_su_reglamento(self):
        d = _inicio()
        assert d.windowTitle() == "Karlos"
        assert "KARLOS" in d._nombre.text()
        assert identidad.en_marcha().version in d._linea_deporte.text()
        assert "Strike Sports Annotation" in d._linea_deporte.text()
        assert "Karate" in d._deporte.text() and "WKF 2026" in d._deporte.text()

    def test_la_cabecera_del_anotador_dice_el_nombre_de_la_edicion(self):
        from karlos_core.views.main_window import MainWindow
        cfg, meta = load_config("karate")
        w = MainWindow(cfg, meta)
        titulo = w._title_lbl.text()
        assert "Karate" in titulo and "ANNOTATOR" not in titulo
        assert "WKF 2026" in w._subtitle_lbl.text()
        for analisis, clave in (("time_motion", "analisis.tm"), ("technical_tactical", "analisis.tt"),
                                ("complete", "analisis.completo")):
            w.set_pro_branding(True, analisis)
            assert w._title_lbl.text() == titulo
            assert w._subtitle_lbl.text() == I18n().t(clave).capitalize()
        w.set_pro_branding(False)
        assert w._title_lbl.text() == titulo
        assert "WKF 2026" in w._subtitle_lbl.text()
        w.close()

    def test_la_cabecera_del_anotador_sigue_al_analisis_activo(self):
        from karlos_core.controllers.annotation_controller import AnnotationController
        cfg, meta = load_config("karate")
        c = AnnotationController(cfg, meta)
        c.aplicar_modo_inicial()
        c._video_path = os.path.join(tempfile.mkdtemp(prefix="karlos_test_"), "no-existe.mp4")
        c._entrar_modo_asistido()
        w = c.window
        titulo = w._title_lbl.text()
        assert w._subtitle_lbl.text() == I18n().t("analisis.completo").capitalize()
        for analisis, clave in (("time_motion", "analisis.tm"), ("technical_tactical", "analisis.tt"),
                                ("complete", "analisis.completo")):
            c._poner_analisis_activo(analisis)
            assert w._subtitle_lbl.text() == I18n().t(clave).capitalize()
            assert w._title_lbl.text() == titulo and "ASSIST" not in titulo.upper()
        c.shortcuts.unregister()

    def test_la_cabecera_del_hub_dice_el_nombre_de_la_edicion(self):
        from karlos_core.views.project_hub import ProjectHubView
        cfg, meta = load_config("karate")
        h = ProjectHubView(cfg.colors, meta)
        assert "KARLOS" in h._title_label.text() and "Karate" in h._title_label.text()
        h._refresh_strings()
        assert "KARLOS" in h._title_label.text() and "Karate" in h._title_label.text()

    def test_el_hub_dice_solo_el_analisis(self):
        from karlos_core.views.project_hub import ProjectHubView
        cfg, meta = load_config("karate")
        h = ProjectHubView(cfg.colors, meta)
        h.set_analisis("complete")
        assert h._etiqueta_analisis.text() == I18n().t("analisis.completo").capitalize()
        h.set_analisis("time_motion")
        assert h._etiqueta_analisis.text() == I18n().t("analisis.tm").capitalize()


class TestElIdioma:
    @pytest.fixture(autouse=True)
    def volver_al_portugues(self):
        yield
        I18n().set_lang("pt")

    def test_cambiarlo_lo_traduce_todo_al_momento(self):
        d = _inicio()
        d._idioma.setCurrentIndex(d._idioma.findData("en"))
        assert I18n().lang == "en"
        assert d._pregunta.text() == "What do you analyse?"
        assert d._tarjetas["complete"].titulo.text() == "Integrated"

    @pytest.mark.parametrize("idioma", list(I18n.LANGS))
    def test_no_queda_ninguna_clave_sin_traducir(self, idioma):
        d = _inicio()
        d._idioma.setCurrentIndex(d._idioma.findData(idioma))
        for w in d.findChildren(QLabel) + [d._entrar, d._volver]:
            assert "analisis." not in w.text() and "deporte." not in w.text()
        d.grab()

    def test_la_primera_vez_es_el_del_sistema(self, monkeypatch):
        from karlos_core.utils import i18n
        QSettings("Karlitos", "Karlos").remove("i18n/language")
        monkeypatch.setattr(i18n, "idioma_del_sistema", lambda local=None: "fr")
        monkeypatch.setattr(I18n, "_instance", None)
        assert I18n().lang == "fr"

    def test_el_del_sistema_si_el_programa_lo_habla_y_si_no_ingles(self):
        from karlos_core.utils.i18n import idioma_del_sistema
        assert idioma_del_sistema("es_EC") == "es"
        assert idioma_del_sistema("pt_PT") == "pt"
        assert idioma_del_sistema("ja_JP") == "ja"
        assert idioma_del_sistema("de_DE") == "en"


class _Ajustes:
    def __init__(self, valor):
        self._valor = valor

    def value(self, clave, defecto=None):
        return defecto if self._valor is None else self._valor


class TestLasCarpetasRecientes:
    def test_una_sola_apuntada_no_se_trocea_letra_a_letra(self):
        assert recientes.recientes(_Ajustes("/Users/x/ID30")) == ["/Users/x/ID30"]

    def test_sin_ninguna(self):
        assert recientes.recientes(_Ajustes(None)) == []
        assert recientes.carpeta_de_arranque(_Ajustes(None)) is None

    def test_el_anotador_abre_la_que_anuncia_el_inicio(self, tmp_path):
        from karlos_core.controllers.annotation_controller import AnnotationController
        con = tmp_path / "ID30"
        con.mkdir()
        (con / "a.mp4").write_bytes(b"")
        identidad.ajustes().setValue(recientes.CLAVE, [str(tmp_path / "no"), str(con)])
        c = AnnotationController.__new__(AnnotationController)
        abiertas = []
        c._load_sessions_from_folder = abiertas.append
        c.window = type("W", (), {"set_status_message": lambda self, m: None})()
        c._auto_load_recent_folder()
        assert abiertas == [str(con)] == [recientes.carpeta_de_arranque(identidad.ajustes())]
