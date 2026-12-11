from __future__ import annotations

import os
import tempfile

import pytest
from PySide6.QtWidgets import QApplication, QDialog, QFormLayout, QLabel, QPushButton

from karlos_core.models.annotation import Annotation
from karlos_core.utils.config_loader import load_config
from karlos_core.utils.i18n import I18n


@pytest.fixture(scope="module")
def config():
    cfg, _ = load_config("karate")
    return cfg


def _anotador():
    from karlos_core.controllers.annotation_controller import AnnotationController
    config, meta = load_config("karate")
    c = AnnotationController(config, meta)
    c.aplicar_modo_inicial()
    c.show()
    c.navigation.show_annotator()
    QApplication.processEvents()
    if not c._en_modo_pro():
        c._video_path = os.path.join(tempfile.mkdtemp(prefix="karlos_test_"), "no-existe.mp4")
        c._entrar_modo_asistido()
    QApplication.processEvents()
    return c


def test_al_entrar_la_barra_de_estado_no_da_instrucciones():
    c = _anotador()
    assert c.window._status_bar.currentMessage() == ""


def test_los_separadores_del_panel_son_lineas_finas():
    c = _anotador()
    assert c.window._tech_splitter.handleWidth() == 1
    assert c.window._log_splitter.handleWidth() == 1


def test_los_botones_de_marca_no_llevan_punto_de_color():
    panel = _anotador().window.video_panel
    for nombre in ("btn_fight_start", "btn_fight_end", "btn_mark_start", "btn_mark_end"):
        assert getattr(panel, nombre).icon().isNull()
    panel._estilo_marcas(True)
    assert panel.btn_mark_start.property("pendiente") is True
    assert panel.btn_mark_start.icon().isNull()


def _guia(config, ancho):
    from karlos_core.views.guided_panel import GuidedPanel
    panel = GuidedPanel(config.colors)
    panel.resize(ancho, 600)
    return panel


def test_las_opciones_cortas_van_en_dos_columnas(config):
    panel = _guia(config, 460)
    opciones = [(f"Opção {n}", f"k{n}") for n in range(1, 7)]
    panel.mostrar_paso("?", opciones, 1, 1, "")
    assert panel._columnas == 2
    assert panel._opciones.itemAtPosition(0, 1) is not None
    assert [panel.clave_de(n) for n in (1, 6)] == ["k1", "k6"]


def test_las_opciones_largas_o_escasas_van_en_una_columna(config):
    panel = _guia(config, 460)
    largas = [("Uma opção com um rótulo bastante comprido para a coluna", f"k{n}") for n in range(6)]
    panel.mostrar_paso("?", largas, 1, 1, "")
    assert panel._columnas == 1
    panel.mostrar_paso("?", [("Sim", "s"), ("Não", "n")], 1, 1, "")
    assert panel._columnas == 1


def test_los_grupos_ocupan_la_fila_entera(config):
    panel = _guia(config, 460)
    opciones = [(f"Opção {n}", f"k{n}") for n in range(1, 6)]
    panel.mostrar_paso("?", opciones, 1, 1, "", grupos=((0, "A"), (3, "B")))
    assert panel._columnas == 2
    cabeceras = [w for tipo, w in panel._piezas if tipo == "grupo"]
    for cabecera in cabeceras:
        indice = panel._opciones.indexOf(cabecera)
        _fila, columna, _alto, ancho = panel._opciones.getItemPosition(indice)
        assert (columna, ancho) == (0, 2)


def test_el_contador_de_pasos_solo_aparece_si_hay_varios(config):
    panel = _guia(config, 460)
    panel.mostrar_paso("?", [("Sim", "s"), ("Não", "n")], 1, 1, "")
    assert panel._progreso.isHidden()
    panel.mostrar_paso("?", [("Sim", "s"), ("Não", "n")], 2, 3, "")
    assert not panel._progreso.isHidden() and panel._progreso.text() == "2/3"


def test_los_estados_explican_en_la_ayuda_y_no_en_pantalla(config):
    from karlos_core.views.panel_fases import PanelFases
    panel = PanelFases(config.colors)
    assert panel._botones
    for estado, boton in panel._botones.items():
        assert boton.toolTip()
        assert boton.property("clase") == "opcion"
    assert "tm.pie" not in I18n._STRINGS and "tm.titulo" not in I18n._STRINGS
    assert not hasattr(panel, "_atleta")
    assert panel._guia.isHidden()


def _fin(**kw):
    from karlos_core.views.fight_end_popup import FightEndPopup
    base = dict(fight_start=51, fight_end=11138, duration=369.9, aka_count=70, ao_count=73,
                aka_label="AKA", ao_label="AO")
    base.update(kw)
    return FightEndPopup(**base)


def _botones(dialogo):
    return [b for b in dialogo.findChildren(QPushButton) if b.text()]


def test_el_fin_del_combate_se_guarda_con_un_boton_de_verdad():
    t = I18n().t
    popup = _fin()
    botones = _botones(popup)
    assert [b.text() for b in botones] == [t("fightend.save")]
    assert botones[0].isDefault() and botones[0].property("clase") == "primario"
    pedidos = []
    popup.finish_and_export_requested.connect(lambda: pedidos.append(1))
    botones[0].click()
    assert pedidos == [1] and popup.result() == QDialog.DialogCode.Accepted
    assert "fightend.subtitle" not in I18n._STRINGS


def test_con_un_atleta_por_analizar_se_ofrece_el_otro():
    t = I18n().t
    popup = _fin(ao_count=0, current_athlete="AKA")
    botones = _botones(popup)
    assert [b.text() for b in botones] == [t("fightend.continue"), t("fightend.analyze", athlete="AO")]
    assert [b.isDefault() for b in botones] == [False, True]
    assert all(b.toolTip() for b in botones)
    pedidos = []
    popup.analyze_other_athlete_requested.connect(lambda: pedidos.append("otro"))
    botones[1].click()
    assert pedidos == ["otro"] and popup.result() == QDialog.DialogCode.Accepted
    seguir = _fin(ao_count=0, current_athlete="AKA")
    seguir.continue_current_requested.connect(lambda: pedidos.append("seguir"))
    _botones(seguir)[0].click()
    assert pedidos == ["otro", "seguir"] and seguir.result() == QDialog.DialogCode.Accepted


def test_con_asaltos_se_ofrece_otro_combate_y_nunca_otro_asalto():
    t = I18n().t
    for asaltos in (1, 3, 5):
        botones = _botones(_fin(num_rounds=asaltos))
        assert [b.text() for b in botones] == [t("fightend.next_fight"), t("fightend.save")]
        assert [b.isDefault() for b in botones] == [False, True]
    for clave in ("fightend.next_round", "fightend.finish", "stat.passada_iniciada"):
        assert clave not in I18n._STRINGS


def test_el_dialogo_de_fin_no_lleva_la_cuenta_de_los_asaltos():
    import inspect
    from karlos_core.controllers.anotador.sesiones import SesionesMixin
    from karlos_core.views.fight_end_popup import FightEndPopup
    assert not hasattr(SesionesMixin, "_on_popup_closed")
    assert "current_round" not in inspect.signature(FightEndPopup.__init__).parameters
    pedidos = []
    popup = _fin(num_rounds=3)
    popup.finish_and_export_requested.connect(lambda: pedidos.append("guardar"))
    _botones(popup)[1].click()
    assert pedidos == ["guardar"] and popup.result() == QDialog.DialogCode.Accepted
    otro = _fin(num_rounds=3)
    otro.next_fight_requested.connect(lambda: pedidos.append("otro"))
    _botones(otro)[0].click()
    assert pedidos == ["guardar", "otro"] and otro.result() == QDialog.DialogCode.Accepted


def test_la_tecla_s_no_hace_nada():
    import inspect
    from karlos_core.controllers.annotation_controller import AnnotationController
    from karlos_core.controllers.shortcut_controller import ShortcutController
    assert "on_split" not in inspect.signature(ShortcutController.__init__).parameters
    assert not hasattr(AnnotationController, "_dividir_aqui")
    assert 'QKeySequence("S")' not in inspect.getsource(ShortcutController)
    for clave in ("stat.dividir_tecnica", "stat.dividido"):
        assert clave not in I18n._STRINGS


def test_una_fila_del_hub_elegida_o_bajo_el_raton_se_pinta(config):
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QStyle, QStyleOptionViewItem
    from karlos_core.views.project_hub import ProjectHubView
    from karlos_core.models.state import FightSession
    hub = ProjectHubView(config.colors, {"id": "karate", "name": "Karate"})
    hub.resize(1200, 600)
    hub.set_sessions([FightSession(id=1, video_path="/v/a.mp4", video_name="a.mp4",
                                   status="Pending", fps=30.0)])
    tabla = hub._table
    delegado = tabla.itemDelegate()
    indice = tabla.model().index(0, 0)
    for elegida, raton in ((True, -1), (False, 0)):
        tabla._fila_hover = raton
        imagen = QImage(400, 40, QImage.Format_ARGB32)
        imagen.fill(0)
        pintor = QPainter(imagen)
        opcion = QStyleOptionViewItem()
        opcion.rect = QRect(0, 0, 400, 36)
        if elegida:
            opcion.state |= QStyle.State_Selected
        delegado.paint(pintor, opcion, indice)
        pintor.end()
        assert imagen.pixelColor(200, 18).alpha() > 0


def _editar(config, **kw):
    from karlos_core.views.edit_annotation_popup import EditAnnotationPopup
    base = dict(athlete="AKA", category="ATTACK", subcategory="HAND TECHNIQUES",
                technique="Gyaku Tsuki", level="Jodan", score="NONE",
                f_start=1200, f_end=1230, duration_s=1.0, round=1,
                notes="", sport_specific_data={})
    base.update(kw)
    return EditAnnotationPopup(annotation=Annotation(**base), config=config, colors=config.colors,
                               sport_id="karate", fps=30.0)


def _rotulos(popup):
    forma = popup._form_layout
    return [forma.itemAt(fila, QFormLayout.LabelRole).widget() for fila in range(forma.rowCount())]


def test_editar_rotula_a_la_izquierda_y_sin_dos_puntos(config):
    popup = _editar(config)
    assert popup._form_layout.rowWrapPolicy() == QFormLayout.DontWrapRows
    rotulos = _rotulos(popup)
    assert len(rotulos) >= 8
    for rotulo in rotulos:
        assert isinstance(rotulo, QLabel) and rotulo.objectName() == "etiquetaCampo"
        assert rotulo.text() and not rotulo.text().rstrip().endswith(":")
        assert rotulo.buddy() is not None
    assert I18n().t("edit.save_changes") == "Salvar"


def test_al_cambiar_de_tecnica_los_rotulos_nuevos_son_iguales(config):
    popup = _editar(config)
    otra = next(popup._technique_combo.itemText(i) for i in range(popup._technique_combo.count())
                if popup._technique_combo.itemText(i) != popup._technique_combo.currentText())
    popup._technique_combo.setCurrentText(otra)
    for rotulo in _rotulos(popup):
        assert rotulo.objectName() == "etiquetaCampo"
        assert not rotulo.text().rstrip().endswith(":")


def test_el_inicio_no_lleva_lema_y_el_deporte_va_al_pie(config):
    from karlos_core.views import dialogo_analisis, dialogo_deporte
    deporte = dialogo_deporte.DialogoDeporte(config.colors)
    analisis = dialogo_analisis.DialogoAnalisis(config.colors)
    assert not hasattr(deporte, "_lema") and not hasattr(analisis, "_lema")
    assert "marca.lema" not in I18n._STRINGS
    assert "Karate" in analisis._deporte.text()
    for tarjeta in analisis._tarjetas.values():
        assert len(tarjeta.subtitulo.text().split()) <= 6
        assert not tarjeta.subtitulo.text().endswith(".")


def test_las_franjas_de_fase_llevan_su_rotulo_y_un_relleno_tenue(config):
    from karlos_core.tiempo_movimiento import rotulo_de_fase
    from karlos_core.views.tinta_tiempo import TintaTiempo
    from karlos_core.views.zoom_bar import ZoomBar
    barra = ZoomBar(config.colors)
    assert barra._rotulo_de_fase("non_fighting") == rotulo_de_fase("non_fighting")
    tinta = TintaTiempo()
    for clave in ("aka", "ao"):
        assert tinta.rellenos[clave + "_suave"].color().alphaF() < tinta.rellenos[clave].color().alphaF()


def test_los_datos_del_combate_caben_sin_subtitulo(config):
    from karlos_core.views.bout_info_popup import BoutInfoPopup
    popup = BoutInfoPopup(sport_id="karate")
    assert "bout.subtitle" not in I18n._STRINGS
    for clave in ("evaluator_name", "evaluator_institution", "analysis_date",
                  "bout_number", "bout_round", "competition_name"):
        assert clave in popup._inputs
    assert popup.height() <= 700
