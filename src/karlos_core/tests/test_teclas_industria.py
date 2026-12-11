from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

_VIDEOS = Path(os.environ.get("KARLOS_VIDEOS", "/nonexistent/karlos_videos"))
VIDEO = next(iter(sorted(_VIDEOS.glob("ID25_*.mp4"))), _VIDEOS / "ID25.mp4")

if VIDEO.exists():
    import tempfile as _tmp
    _limpio = Path(_tmp.mkdtemp(prefix="karlos_test_")) / VIDEO.name
    _limpio.symlink_to(VIDEO)
    VIDEO = _limpio


@pytest.fixture(scope="module")
def vm():
    QApplication.instance() or QApplication([])
    if not VIDEO.exists():
        pytest.skip("sin los vídeos")
    from karlos_core.utils.config_loader import load_config
    from karlos_core.controllers.video_manager import VideoManager
    cfg, _ = load_config("karate")
    v = VideoManager(cfg.video)
    assert v.load(str(VIDEO))
    yield v
    v.release()


def test_J_y_L_mueven_un_fotograma(vm):
    vm.goto(4000)
    vm.step(1);  assert vm.current_frame == 4001
    vm.step(-1); assert vm.current_frame == 4000


def test_con_shift_van_de_diez_en_diez(vm):
    vm.goto(4000)
    vm.step(10);  assert vm.current_frame == 4010
    vm.step(-10); assert vm.current_frame == 4000


def test_el_shuttle_ya_no_existe(vm):
    for nombre in ("shuttle", "parar_shuttle", "shuttle_speed", "_rebobinar"):
        assert not hasattr(vm, nombre)


def _anotador_pro():
    from karlos_core.utils.i18n import I18n
    from karlos_core.utils.config_loader import load_config
    from karlos_core.controllers.annotation_controller import AnnotationController
    QApplication.instance() or QApplication([])
    I18n().set_lang("pt")
    cfg, meta = load_config("karate")
    c = AnnotationController(cfg, meta)
    c.aplicar_modo_inicial()
    c.show()
    c.navigation.show_annotator()
    if not c._en_modo_pro():
        c._video_path = os.path.join(tempfile.mkdtemp(prefix="karlos_test_"), "falso.mp4")
        c._entrar_modo_asistido()
    QApplication.processEvents()
    return c


def test_en_pro_la_I_marca_en_vez_de_regañar():
    c = _anotador_pro()
    llamadas = []
    c.shortcuts._on_mark_start = lambda: llamadas.append("I")
    c.shortcuts._despachar_i()
    assert llamadas == ["I"]


def test_en_pro_la_O_cierra_la_accion():
    c = _anotador_pro()
    llamadas = []
    c.shortcuts._on_mark_end = lambda: llamadas.append("O")
    c.shortcuts._despachar_o()
    assert llamadas == ["O"]


def test_la_F_es_el_inicio_del_combate_en_los_dos_modos():
    for pro in (True, False):
        c = _anotador_pro() if pro else None
        if c is None:
            break
        llamadas = []
        c.fight_controller.on_fight_start = lambda: llamadas.append("combate")
        c.shortcuts._fight = c.fight_controller
        c.shortcuts._despachar_f()
        assert llamadas == ["combate"]


def test_el_boton_de_inicio_de_combate_anuncia_F_sin_shift():
    c = _anotador_pro()
    from PySide6.QtWidgets import QLabel
    assert "F" in [w.text() for w in c.window.video_panel.btn_fight_start.findChildren(QLabel)]
    assert "⇧" not in c.window.video_panel.btn_fight_start.text()


def test_los_botones_anuncian_la_tecla_de_la_industria():
    c = _anotador_pro()
    from PySide6.QtWidgets import QPushButton
    from PySide6.QtWidgets import QLabel
    vis = [b.text() for b in c.window.video_panel.findChildren(QLabel)]
    assert any("I" == t for t in vis)
    assert any("O" == t for t in vis)


def test_bajar_lleva_al_siguiente_intercambio():
    c = _anotador_pro()
    if not VIDEO.exists():
        pytest.skip("sin los vídeos")
    assert c.video_manager.load(str(VIDEO))
    c.video_manager.fight_start = 100
    c.video_manager.fight_end = 9000
    for f0, f1 in ((1000, 1500), (3000, 3600)):
        for atleta in ("AKA", "AO"):
            c.window.table_view.add_annotation(_parada_anotada(f0, f1, atleta))
    c.video_manager.goto(0)
    for esperado in (100, 1000, 1500, 3000, 3600):
        c._ir_a_intercambio(+1)
        assert c.video_manager.current_frame == esperado
    c._ir_a_intercambio(-1)
    assert c.video_manager.current_frame == 3000


def test_sin_paradas_analizadas_lo_dice_en_vez_de_no_hacer_nada():
    c = _anotador_pro()
    if not VIDEO.exists():
        pytest.skip("sin los vídeos")
    c.video_manager.load(str(VIDEO))
    c.video_manager.fight_start = None
    c.video_manager.fight_end = None
    c._descansos = []
    avisos = []
    c.window.set_status_message = lambda m: avisos.append(m)
    c._ir_a_intercambio(+1)
    from karlos_core.utils.i18n import I18n
    assert avisos and avisos[0] == I18n().t("stat.sem_paradas_analisadas")


def _parada_anotada(f0, f1, atleta):
    from karlos_core.models.annotation import Annotation
    return Annotation(f_start=f0, f_end=f1, athlete=atleta,
                      category="REFEREE STOP", subcategory="REFEREE STOP",
                      technique="Referee")


def _con_parada():
    c = _anotador_pro()
    c.window.table_view.add_annotation(_parada_anotada(1000, 1500, "AKA"))
    c.window.table_view.add_annotation(_parada_anotada(1000, 1495, "AO"))
    return c


def test_el_aviso_no_cuenta_dos_veces_la_misma_parada():
    c = _con_parada()
    assert len(c._paradas_ordenadas()) == 1


def test_ajustar_una_parada_no_mueve_las_demas():
    c = _con_parada()
    c.window.table_view.select_record(0)
    c.video_manager._current_frame = 1054
    c._set_selected_frame("start")
    c.window.table_view.select_record(0)
    c.video_manager._current_frame = 1600
    c._set_selected_frame("end")
    assert [(int(a.f_start), int(a.f_end)) for a in c.window.table_view.records] == [
        (1054, 1600), (1000, 1495)]


def test_una_accion_normal_no_arrastra_a_nadie():
    from karlos_core.models.annotation import Annotation
    c = _anotador_pro()
    for atleta in ("AKA", "AO"):
        c.window.table_view.add_annotation(Annotation(
            f_start=1000, f_end=1050, athlete=atleta, category="ATTACK",
            subcategory="HAND TECHNIQUES", technique="Gyaku Tsuki"))
    c.window.table_view.select_record(0)
    c.video_manager._current_frame = 1020
    c._set_selected_frame("start")
    assert [int(a.f_start) for a in c.window.table_view.records] == [1020, 1000]
