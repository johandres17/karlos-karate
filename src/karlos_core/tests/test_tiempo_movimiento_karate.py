from __future__ import annotations

import tempfile
import os
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from karlos_core import catalogo

_VIDEOS = Path(os.environ.get("KARLOS_VIDEOS", "/nonexistent/karlos_videos"))
VIDEO = next(iter(sorted(_VIDEOS.glob("ID25_*.mp4"))), _VIDEOS / "ID25.mp4")
if VIDEO.exists():
    _limpio = Path(tempfile.mkdtemp(prefix="karlos_tm_kar_")) / VIDEO.name
    _limpio.symlink_to(VIDEO)
    VIDEO = _limpio

FASE = "PHASE"


@pytest.fixture()
def k(monkeypatch):
    if not VIDEO.exists():
        pytest.skip("sin los vídeos")
    from karlos_core import identidad
    from karlos_core.controllers.annotation_controller import AnnotationController
    from karlos_core.utils.config_loader import load_config
    from karlos_core.utils.i18n import I18n
    monkeypatch.setattr(QMessageBox, "question",
                        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))
    QApplication.instance() or QApplication([])
    I18n().set_lang("pt")
    catalogo.establecer("karate")
    cfg, meta = load_config("karate")
    identidad.ajustes().setValue("inicio/analisis", "technical_tactical")
    ctl = AnnotationController(cfg, meta)
    ctl.aplicar_modo_inicial()
    ctl.show()
    ctl.navigation.show_annotator()
    assert ctl.video_manager.load(str(VIDEO))
    ctl._video_path = str(VIDEO)
    ctl._entrar_modo_asistido()
    ctl.video_manager.fight_start = 100
    ctl.video_manager.fight_end = 9000
    ctl.window.annotation_panel.set_athlete("AKA")
    QApplication.processEvents()
    yield ctl
    identidad.ajustes().remove("inicio/analisis")


def _analisis(c, cual):
    c._poner_analisis_activo(cual)
    c._aplicar_analisis()
    QApplication.processEvents()


def _pulsar(c, tecla, modificador=Qt.NoModifier):
    QTest.keyClick(c.window, tecla, modificador)
    QApplication.processEvents()


def _filas(c, categoria=None):
    return [r for r in c.window.table_view.records
            if categoria is None or getattr(r, "category", "") == categoria]


def test_los_digitos_marcan_fases_y_no_crean_la_tecnica_que_tienen_asignada(k):
    _analisis(k, "time_motion")
    assert k._en_modo_fases(), "el tiempo-movimiento entra ya en la pasada de fases"

    for frame, tecla in ((1000, Qt.Key_1), (1500, Qt.Key_2),
                         (2000, Qt.Key_3), (2500, Qt.Key_4)):
        k.video_manager.goto(frame)
        _pulsar(k, tecla)

    fases = _filas(k, FASE)
    assert [(r.f_start, r.technique) for r in sorted(fases, key=lambda r: r.f_start)] == [
        (1000, "fighting"), (1500, "non_fighting"),
        (2000, "stoppage"), (2500, "unobservable")], "las cuatro, en su tecla"
    assert _filas(k, "ATTACK") == [], "ningún ataque inventado por pulsar 1 o 3"
    assert _filas(k, "DEFENSE") == [], "ni una defensa por pulsar 2 o 4"
    assert len(_filas(k)) == len(fases), "en el registro solo hay fases"


def test_c_v_y_h_no_marcan_fases_en_karate_porque_son_las_faltas(k):
    from karlos_core.tiempo_movimiento import letras_de_fase
    assert letras_de_fase() == (), "ninguna letra de fase en karate"
    _analisis(k, "time_motion")
    k.video_manager.goto(1200)
    for tecla in (Qt.Key_C, Qt.Key_V, Qt.Key_H):
        _pulsar(k, tecla)
    assert _filas(k, FASE) == [], "ni C, ni V, ni H marcan una fase"


def test_el_cuarto_estado_se_guarda_y_vuelve(k, tmp_path):
    from karlos_core.models.fases import Fases, UNOBSERVABLE
    _analisis(k, "time_motion")
    for frame, tecla in ((1000, Qt.Key_1), (1800, Qt.Key_4)):
        k.video_manager.goto(frame)
        _pulsar(k, tecla)
    marcas = k._fases_a_lista()
    assert {m["fase"] for m in marcas} == {"fighting", UNOBSERVABLE}
    vueltas = Fases.de_lista([{"fotograma": m["fotograma"], "fase": m["fase"]}
                              for m in marcas])
    assert [e for _f, e in vueltas.marcas] == ["fighting", UNOBSERVABLE]


def test_en_el_tecnico_tactico_del_karate_la_accion_no_pide_el_final(k):
    _analisis(k, "technical_tactical")
    assert not k._en_modo_fases(), "aquí las teclas son de las acciones"
    assert k._modo_eventos(), "la acción es un evento, no un intervalo"


def test_las_columnas_del_informe_son_las_del_deporte():
    from karlos_core.tiempo_movimiento import estados_activos
    catalogo.establecer("karate")
    assert estados_activos() == ("fighting", "non_fighting", "stoppage", "unobservable")
