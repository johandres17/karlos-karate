from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from karlos_core import catalogo
from karlos_core.models.annotation import Annotation
from karlos_core.models.state import FightSession
from karlos_core.utils.config_loader import load_config
from karlos_core.utils.i18n import I18n


def _video(carpeta: Path, nombre: str) -> Path:
    import cv2
    import numpy as np
    ruta = carpeta / nombre
    w = cv2.VideoWriter(str(ruta), cv2.VideoWriter_fourcc(*"mp4v"), 25.0, (64, 48))
    for i in range(40):
        w.write(np.full((48, 64, 3), i * 5 % 255, dtype=np.uint8))
    w.release()
    return ruta


def _fila(tecnica: str, ini: int, fin: int) -> Annotation:
    return Annotation(athlete="AKA", category="ATTACK", subcategory="HAND TECHNIQUES",
                      technique=tecnica, level="Chudan", f_start=ini, f_end=fin)


@pytest.fixture()
def avisos(monkeypatch):
    QApplication.instance() or QApplication([])
    vistos: list[str] = []
    for nombre in ("critical", "warning", "information"):
        monkeypatch.setattr(QMessageBox, nombre,
                            staticmethod(lambda *a, **k: vistos.append(str(a[1]))))
    monkeypatch.setattr(QMessageBox, "question",
                        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))
    return vistos


def test_un_csv_cuyo_video_no_abre_deja_el_combate_anterior(tmp_path, avisos, monkeypatch):
    from karlos_core.controllers.annotation_controller import AnnotationController
    I18n().set_lang("pt")
    catalogo.establecer("karate")
    previo = _video(tmp_path, "A.mp4")
    roto = tmp_path / "B.mp4"
    roto.write_bytes(b"no es un video")
    csv = catalogo.activo().salidas().libro_del_combate()
    datos = tmp_path / "B.xlsx"
    csv.escribir(datos, [_fila("Mae Geri", 3, 6)], video=str(roto), fps=25.0)
    cfg, meta = load_config("karate")
    c = AnnotationController(cfg, meta)
    c.sessions = [FightSession(id=1, video_path=str(previo), video_name=previo.name,
                               status="Pending", fps=25.0)]
    c._on_session_selected(0)
    c.window.table_view.add_annotation(_fila("Gyaku Tsuki", 5, 8))
    vm = c.video_manager
    vm.fight_start, vm.fight_end = 2, 30
    vm.goto(12)
    estados: list[str] = []
    monkeypatch.setattr(c.window, "set_status_message", lambda m, *a, **k: estados.append(m))
    monkeypatch.setattr(QFileDialog, "getOpenFileName",
                        staticmethod(lambda *a, **k: (str(datos), "")))
    c._cargar_libro_combate()
    assert c._video_path == str(previo) and vm.is_loaded
    assert (vm.fight_start, vm.fight_end, vm.current_frame) == (2, 30, 12)
    assert [f.technique for f in c.window.table_view.records] == ["Gyaku Tsuki"]
    assert avisos and estados[-1] == I18n().t("stat.libro_sin_video", nome="B.xlsx")
    c._save_session()
    assert not (tmp_path / ".karlos_sessions" / "B__default__1.karlos").exists()
    c.shortcuts.unregister()


def test_el_aviso_esta_en_las_seis_lenguas():
    textos = set()
    try:
        for lengua in ("es", "en", "fr", "pt", "it", "ja"):
            I18n().set_lang(lengua)
            texto = I18n().t("stat.libro_sin_video", nome="B.xlsx")
            assert "B.xlsx" in texto and "stat." not in texto
            textos.add(texto)
    finally:
        I18n().set_lang("pt")
    assert len(textos) == 6
