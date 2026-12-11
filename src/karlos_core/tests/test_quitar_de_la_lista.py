from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from karlos_core import catalogo
from karlos_core.controllers.session_manager import SessionManager
from karlos_core.models.annotation import Annotation
from karlos_core.utils.config_loader import load_config


@pytest.fixture(autouse=True)
def qt(monkeypatch):
    QApplication.instance() or QApplication([])
    monkeypatch.setattr(QMessageBox, "question",
                        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: None))
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: None))


def _video(carpeta: Path, nombre: str) -> Path:
    import cv2
    import numpy as np
    ruta = carpeta / nombre
    w = cv2.VideoWriter(str(ruta), cv2.VideoWriter_fourcc(*"mp4v"), 25.0, (64, 48))
    for i in range(20):
        w.write(np.full((48, 64, 3), i * 10 % 255, dtype=np.uint8))
    w.release()
    return ruta


def _guardar(video: Path, ocasion: int = 1) -> Path:
    fila = Annotation(athlete="AKA", category="ATTACK", subcategory="HAND TECHNIQUES",
                      technique="Gyaku Tsuki", level="Chudan", f_start=5, f_end=8)
    return Path(SessionManager().save_session(
        video_path=str(video), bout_info={"competition_name": "x"}, fight_start=1,
        fight_end=19, records=[fila], occasion=ocasion))


def _controlador(carpeta: Path):
    from karlos_core.controllers.annotation_controller import AnnotationController
    catalogo.establecer("karate")
    cfg, meta = load_config("karate")
    c = AnnotationController(cfg, meta)
    c._load_sessions_from_folder(str(carpeta))
    return c


@pytest.mark.parametrize("activo", [False, True])
def test_quitar_de_la_lista_no_borra_el_registro(tmp_path, activo):
    catalogo.establecer("karate")
    videos = [_video(tmp_path, "A.mp4"), _video(tmp_path, "B.mp4")]
    rutas = [_guardar(v) for v in videos]
    antes = [r.read_bytes() for r in rutas]
    c = _controlador(tmp_path)
    if activo:
        c._on_session_selected(0)
    c._on_delete_session(0)
    assert [Path(s.video_path).name for s in c.sessions] == ["B.mp4"]
    assert [r.read_bytes() for r in rutas] == antes
    c.shortcuts.unregister()


def test_tampoco_en_una_pasada_que_no_es_la_primera(tmp_path):
    catalogo.establecer("karate")
    video = _video(tmp_path, "A.mp4")
    primera = _guardar(video)
    SessionManager.create_round(str(video), "default", 2, "Pass 2")
    segunda = _guardar(video, 2)
    assert segunda != primera and segunda.exists()
    assert SessionManager.get_active_round(str(video))["occasion"] == 2
    antes = (primera.read_bytes(), segunda.read_bytes())
    c = _controlador(tmp_path)
    c._on_delete_session(0)
    assert c.sessions == []
    assert (primera.read_bytes(), segunda.read_bytes()) == antes
    c.shortcuts.unregister()
