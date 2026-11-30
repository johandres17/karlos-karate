from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication, QPushButton


@pytest.fixture(scope="module", autouse=True)
def qt_app():
    yield QApplication.instance() or QApplication([])


def _anotador(pro: bool):
    from karlos_core.utils.config_loader import load_config
    from karlos_core.controllers.annotation_controller import (
        AnnotationController,
    )
    config, meta = load_config("karate")
    c = AnnotationController(config, meta)
    c.aplicar_modo_inicial()
    c.show()
    c.navigation.show_annotator()
    QApplication.processEvents()
    if pro and not c._en_modo_pro():
        c._video_path = "/tmp/no-existe.mp4"
        c._entrar_modo_asistido()
    QApplication.processEvents()
    return c


def _visibles(c) -> list[str]:
    return [b.text().strip() for b in c.window.findChildren(QPushButton)
            if b.isVisibleTo(c.window) and b.text().strip()]


def test_pro_solo_deja_los_botones_que_se_usan():
    c = _anotador(pro=True)
    assert c._en_modo_pro()
    assert sorted(_visibles(c)) == sorted([
        "▶", "🔊",
        "Início Luta [F]", "Fim Luta [G]",
        "INÍCIO [I]", "FIM [O]",
        "←  Hub", "Dados do combate", "Importar",
        "Exportar", "Ver relatório",
        "Análise…",
        "AKA", "AO",
    ])


def test_la_etiqueta_de_illegal_dice_la_tecla_que_es():
    c = _anotador(pro=False)
    assert "Illegal [⇧D]" in _visibles(c)
    assert "Illegal [D]" not in _visibles(c)


def test_abrir_video_sigue_estando_en_ctrl_o():
    from PySide6.QtGui import QKeySequence
    from PySide6.QtWidgets import QApplication as _QA
    c = _anotador(pro=True)
    secuencias = [s.key().toString() for s in c.window.findChildren(
        __import__("PySide6.QtGui", fromlist=["QShortcut"]).QShortcut)]
    assert any(QKeySequence(s) == QKeySequence("Ctrl+O") for s in secuencias if s)


def test_en_pro_no_quedan_botones_de_falta_a_la_vista():
    c = _anotador(pro=True)
    vis = _visibles(c)
    assert not [t for t in vis
                if any(k in t for k in ("Contact", "Target", "Illegal", "Procedure"))]


def test_la_tabla_completa_sigue_teniendo_puerta():
    c = _anotador(pro=True)
    assert c.window.table_view.parent() is c.window.log_dialog
    assert not c.window.log_dialog.isVisible()
    c.window.log_compacto.tabla_pedida.emit()
    QApplication.processEvents()
    assert c.window.log_dialog.isVisible()


def _con_video(pro: bool = True):
    c = _anotador(pro=pro)
    c._video_path = "/tmp/falso.mp4"
    c.video_manager.fight_start = 10
    return c


def test_el_boton_INICIO_abre_el_arbol_igual_que_la_tecla():
    c = _con_video()
    llamadas = []
    c._marcar_inicio = lambda: llamadas.append("inicio")
    c.window.video_panel.mark_start_requested.emit()
    QApplication.processEvents()
    assert llamadas == ["inicio"]


def test_el_boton_FIM_va_por_donde_va_la_tecla():
    c = _con_video()
    llamadas = []
    c._marcar_fin = lambda: llamadas.append("fin")
    c.window.video_panel.mark_end_requested.emit()
    QApplication.processEvents()
    assert llamadas == ["fin"]


class _SesionFalsa:
    def __init__(self, anotaciones):
        self.annotations = anotaciones


def _una_anotacion():
    from karlos_core.models.annotation import Annotation
    return Annotation(f_start=100, f_end=120, athlete="AKA", category="ATTACK",
                      subcategory="HAND TECHNIQUES", technique="Gyaku Tsuki",
                      level="Jodan")


def test_en_pro_ver_relatorio_abre_el_del_entrenador():
    c = _anotador(pro=True)
    ses = _SesionFalsa([_una_anotacion()])
    c.sessions = [ses]
    abiertos = []
    c._abrir_relatorio = lambda s: abiertos.append(s)
    c._on_view_report(0)
    assert abiertos == [ses]


def test_el_informe_del_entrenador_se_monta_de_verdad():
    c = _anotador(pro=True)
    c._bout_info.update({"athlete_a_name": "A. UNO", "athlete_b_name": "B. DOS"})
    c._abrir_relatorio(_SesionFalsa([_una_anotacion()]))
    QApplication.processEvents()
    rel = getattr(c, "_relatorio", None)
    assert rel is not None and rel.isVisible()


def test_en_pro_los_botones_viven_en_la_banda_del_titulo():
    c = _anotador(pro=True)
    w = c.window
    assert not w._action_bar_widget.isVisible(), "la fila suelta sobra en PRO"
    assert not w._sep_barra.isVisible()
    for btn in w._botones_barra:
        assert btn.isVisibleTo(w), btn.text()


def test_fuera_de_pro_los_botones_vuelven_a_su_fila():
    c = _anotador(pro=False)
    w = c.window
    assert w._action_bar_widget.isVisible()
    for btn in w._botones_barra:
        assert btn.isVisibleTo(w), btn.text()


def test_en_pro_el_cronometro_se_mete_en_la_fila_de_controles():
    c = _anotador(pro=True)
    vp = c.window.video_panel
    assert not vp._franja.isVisible()
    for w in (vp._fight_timer, vp._live_stats):
        assert w.isVisibleTo(vp), "el dato no puede perderse por el camino"


def test_el_video_se_reescala_al_cambiar_de_tamano():
    import numpy as np
    from karlos_core.utils.config_loader import load_config
    from karlos_core.views.video_panel import VideoPanelView
    cfg, _ = load_config("karate")
    vp = VideoPanelView(cfg.colors, cfg.video)
    vp.aplicar_modo(True)
    vp.resize(700, 480)
    vp.show()
    QApplication.processEvents()
    vp.update_frame_display(np.zeros((1080, 1920, 3), dtype=np.uint8))
    QApplication.processEvents()
    chico = vp.display.pixmap().height()
    vp.resize(1500, 1000)
    QApplication.processEvents()
    QApplication.processEvents()
    assert vp.display.pixmap().height() > chico + 100, (
        f"seguía en {chico}px tras agrandar el panel")


def test_el_video_se_pinta_con_los_pixeles_reales_de_la_pantalla(monkeypatch):
    import numpy as np
    from karlos_core.utils.config_loader import load_config
    from karlos_core.views.video_panel import VideoPanelView
    cfg, _ = load_config("karate")
    vp = VideoPanelView(cfg.colors, cfg.video)
    vp.resize(1000, 700)
    vp.show()
    QApplication.processEvents()
    monkeypatch.setattr(VideoPanelView, "_densidad_de_pantalla", lambda self: 2.0)
    fotograma = np.zeros((1080, 1920, 3), dtype=np.uint8)
    fotograma[:, ::2] = 255
    pm = vp._pixmap_para_pantalla(fotograma)
    assert pm.devicePixelRatio() == 2.0
    ancho_puntos = vp.display.width()
    assert pm.width() >= 2 * ancho_puntos - 2 or pm.height() >= 2 * vp.display.height() - 2, (
        f"pintado a {pm.width()}x{pm.height()} px en un panel de {ancho_puntos} puntos a densidad 2")
    img = pm.toImage()
    grises = {img.pixelColor(x, pm.height() // 2).red() for x in range(40, 80)}
    assert any(20 < g < 235 for g in grises), "se escaló sin filtrar"


def test_el_recuento_se_refresca_al_cargar_un_combate():
    from karlos_core.models.annotation import Annotation
    c = _anotador(pro=True)
    vistos = []
    c.window.video_panel.update_live_stats = (
        lambda aka, ao, total, elapsed: vistos.append((aka, ao, total)))
    for atleta, score in (("AKA", ""), ("AO", "YUKO"), ("AO", "YUKO")):
        c.window.table_view.add_annotation(Annotation(
            f_start=100, f_end=120, athlete=atleta, category="ATTACK",
            subcategory="HAND TECHNIQUES", technique="Gyaku Tsuki",
            score=score))
    c.video_manager._current_frame = 500
    c._update_live_stats()
    assert vistos and vistos[-1] == (0, 2, 3), vistos[-1]


def test_el_marcador_muestra_como_iba_EN_ESE_PUNTO():
    from karlos_core.models.annotation import Annotation
    c = _anotador(pro=True)
    vistos = []
    c.window.video_panel.update_live_stats = (
        lambda aka, ao, total, elapsed: vistos.append((aka, ao)))
    for f0, atleta in ((1000, "AO"), (5000, "AO")):
        c.window.table_view.add_annotation(Annotation(
            f_start=f0, f_end=f0 + 20, athlete=atleta, category="ATTACK",
            subcategory="HAND TECHNIQUES", technique="Gyaku Tsuki",
            score="YUKO"))
    c.video_manager._current_frame = 2000
    c._update_live_stats()
    assert vistos[-1] == (0, 1), f"a mitad debe ir 0-1, va {vistos[-1]}"
    c.video_manager._current_frame = 9000
    c._update_live_stats()
    assert vistos[-1] == (0, 2)


def test_editar_lleva_el_video_a_la_accion_para_que_se_vea_el_cambio(monkeypatch):
    from karlos_core.models.annotation import Annotation
    from karlos_core.views.edit_annotation_popup import EditAnnotationPopup
    c = _anotador(pro=True)
    c.window.table_view.add_annotation(Annotation(
        f_start=5000, f_end=5030, athlete="AKA", category="ATTACK",
        subcategory="HAND TECHNIQUES", technique="Gyaku Tsuki", score="NONE"))
    editada = Annotation(
        f_start=5000, f_end=5030, athlete="AKA", category="ATTACK",
        subcategory="HAND TECHNIQUES", technique="Gyaku Tsuki", score="YUKO")
    monkeypatch.setattr(EditAnnotationPopup, "exec",
                        lambda self: EditAnnotationPopup.Accepted)
    original = EditAnnotationPopup.__init__

    def init(self, **kw):
        original(self, **kw)
        self.edited = editada
    monkeypatch.setattr(EditAnnotationPopup, "__init__", init)

    saltos = []
    monkeypatch.setattr(type(c.video_manager), "goto",
                        lambda self, f: saltos.append(int(f)) or True)
    c._on_edit_annotation(0)
    assert saltos and saltos[-1] == 5000, \
        "editar tiene que dejar el vídeo en la acción editada"


def test_las_faltas_tambien_van_por_donde_esta_el_video():
    from karlos_core.models.annotation import Annotation
    c = _anotador(pro=True)
    for f0 in (1000, 3000, 5000):
        c.window.table_view.add_annotation(Annotation(
            f_start=f0, f_end=f0 + 20, athlete="AO", category="ATTACK",
            subcategory="HAND TECHNIQUES", technique="Gyaku Tsuki",
            sport_specific_data={"sanction": "Contact"}))
    cf = c.window.video_panel.contador_faltas
    c.video_manager._current_frame = 3500
    c._update_live_stats()
    assert (cf._aka, cf._ao) == (0, 2), (cf._aka, cf._ao)
    assert "CHUI-2" in cf.toolTip()
    c.video_manager._current_frame = 9000
    c._update_live_stats()
    assert (cf._aka, cf._ao) == (0, 3)
    assert "CHUI-3" in cf.toolTip()


def test_el_boton_de_reproducir_es_un_simbolo_en_pro():
    c = _anotador(pro=True)
    b = c.window.video_panel.btn_play
    assert b.text() in ("▶", "⏸"), b.text()
    assert "[K]" in b.toolTip(), b.toolTip()
    c.window.video_panel.update_play_button(True)
    assert c.window.video_panel.btn_play.text() == "⏸"


def test_los_mensajes_de_estado_salen_traducidos():
    from karlos_core.utils.i18n import I18n
    i = I18n(); i.set_lang("pt")
    for clave, kw, debe in (
            ("wf.start", {"frame": "1854"}, "INÍCIO"),
            ("stat.active_session", {"name": "x.mp4"}, "Sessão"),
            ("stat.new_session", {"label": "Passe 1"}, "Sessão"),
            ("stat.session_restored", {"n": "228", "athlete": "Passe 1"}, "anotações")):
        texto = i.t(clave, **kw)
        assert debe in texto, f"{clave}: {texto}"
        assert "at frame" not in texto and "press [" not in texto, texto


def test_ningun_mensaje_de_estado_queda_escrito_en_ingles():
    import pathlib
    import re
    raiz = pathlib.Path(__file__).resolve().parents[1]
    patron = re.compile(r'set_status_message\(\s*f?"([^"]{10,})"')
    ingles = re.compile(
        r"\b(press|select|mark|first|session|sessions|annotation|annotations|"
        r"exported|updated|completed|loaded|ready|rounds|awarded|previous|"
        r"repeat|cancelled|pending|videos|folder|Unknown|Auto)\b")
    espanol = re.compile(
        r"\b(pulse|elija|seleccione|primero|despues|después|acción|acciones|"
        r"anotación|anotacion|siguiente|combate|archivos|borrado)\b", re.I)
    malos = []
    for ruta in [*raiz.rglob("*.py"), *(raiz.parent / "karlos_karate").rglob("*.py")]:
        if "tests" in ruta.parts:
            continue
        for m in patron.finditer(ruta.read_text(encoding="utf-8")):
            texto = re.sub(r"\{[^}]*\}", " ", m.group(1))
            if ingles.search(texto):
                malos.append(f"[en] {ruta.name}: {texto[:64]}")
            elif espanol.search(texto):
                malos.append(f"[es] {ruta.name}: {texto[:64]}")
    assert not malos, "la barra de estado no habla portugués:\n  " + "\n  ".join(malos)


