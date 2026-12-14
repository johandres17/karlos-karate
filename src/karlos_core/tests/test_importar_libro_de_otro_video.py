from __future__ import annotations

import json
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from karlos_core import catalogo
from karlos_core.controllers.session_manager import SessionManager
from karlos_core.models.annotation import Annotation
from karlos_core.utils.config_loader import load_config


@pytest.fixture(autouse=True)
def qt(monkeypatch):
    QApplication.instance() or QApplication([])

    def pregunta(*a, **k):
        botones = a[3] if len(a) > 3 else QMessageBox.Yes
        return QMessageBox.Ok if botones & QMessageBox.Ok else QMessageBox.Yes

    monkeypatch.setattr(QMessageBox, "question", staticmethod(pregunta))
    for nombre in ("information", "warning", "critical"):
        monkeypatch.setattr(QMessageBox, nombre, staticmethod(lambda *a, **k: None))


def _video(carpeta: Path, nombre: str) -> Path:
    import cv2
    import numpy as np
    ruta = carpeta / nombre
    w = cv2.VideoWriter(str(ruta), cv2.VideoWriter_fourcc(*"mp4v"), 25.0, (64, 48))
    for i in range(40):
        w.write(np.full((48, 64, 3), i * 5 % 255, dtype=np.uint8))
    w.release()
    return ruta


def _fila(tecnica: str, ini: int, fin: int, atleta: str = "AKA") -> Annotation:
    return Annotation(athlete=atleta, category="ATTACK", subcategory="HAND TECHNIQUES",
                      technique=tecnica, level="Chudan", f_start=ini, f_end=fin)


def _disco(video: Path) -> dict:
    ruta = video.parent / ".karlos_sessions" / f"{video.stem}__default__1.karlos"
    return json.loads(ruta.read_text(encoding="utf-8"))


def _tecnicas(filas) -> list[str]:
    return [f.technique for f in filas]


def _preparar(tmp_path: Path, monkeypatch, b_en_la_lista: bool = True):
    catalogo.establecer("karate")
    carpeta_a = tmp_path / "videos"
    carpeta_a.mkdir()
    carpeta_b = carpeta_a if b_en_la_lista else tmp_path / "otra"
    carpeta_b.mkdir(exist_ok=True)
    a, b = _video(carpeta_a, "A.mp4"), _video(carpeta_b, "B.mp4")
    SessionManager().save_session(
        video_path=str(a), bout_info={"competition_name": "x", "athlete_a_name": "Ana"},
        fight_start=1, fight_end=39, records=[_fila("Gyaku Tsuki", 5, 8), _fila("Mae Geri", 10, 12)])
    libro = carpeta_b / "B_karlos.xlsx"
    catalogo.activo().salidas().libro_del_combate().escribir(
        libro, [_fila("Uraken", 6, 9), _fila("Mawashi Geri", 15, 18, "AO")],
        bout_info={"competition_name": "x", "athlete_a_name": "Bea"},
        video=str(b), fps=25.0, fight_start=1, fight_end=39)
    from karlos_core.controllers.annotation_controller import AnnotationController
    cfg, meta = load_config("karate")
    c = AnnotationController(cfg, meta)
    c._load_sessions_from_folder(str(carpeta_a))
    c._on_session_selected(0)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *x, **k: (str(libro), "")))
    c._cargar_libro_combate()
    return c, a, b


@pytest.mark.parametrize("b_en_la_lista", [True, False])
def test_lo_importado_va_a_la_sesion_del_video_del_libro(tmp_path, monkeypatch, b_en_la_lista):
    c, a, b = _preparar(tmp_path, monkeypatch, b_en_la_lista)
    sesion_a = next(s for s in c.sessions if s.video_path == str(a))
    sesion_b = next(s for s in c.sessions if Path(s.video_path).resolve() == b.resolve())
    assert len(c.sessions) == 2
    assert c.sessions[c.active_session_idx] is sesion_b
    assert _tecnicas(sesion_a.annotations) == ["Gyaku Tsuki", "Mae Geri"]
    assert sesion_a.bout_metadata.get("athlete_a_name") == "Ana"
    assert _tecnicas(sesion_b.annotations) == ["Uraken", "Mawashi Geri"]
    assert sesion_b.bout_metadata.get("athlete_a_name") == "Bea"
    c._on_back_to_hub()
    assert _tecnicas(sesion_a.annotations) == ["Gyaku Tsuki", "Mae Geri"]
    assert _tecnicas(sesion_b.annotations) == ["Uraken", "Mawashi Geri"]
    c.shortcuts.unregister()


def test_terminar_marca_concluido_el_video_del_libro(tmp_path, monkeypatch):
    c, a, b = _preparar(tmp_path, monkeypatch)
    c._on_finish_and_export()
    assert _disco(a)["concluido"] is False
    assert _disco(b)["concluido"] is True
    assert [a["technique"] for a in _disco(a)["annotations"]] == ["Gyaku Tsuki", "Mae Geri"]
    c.shortcuts.unregister()


def test_el_conjunto_del_hub_no_pone_lo_de_b_bajo_a(tmp_path, monkeypatch):
    c, a, b = _preparar(tmp_path, monkeypatch)
    c._on_finish_and_export()
    salida = tmp_path / "salida"
    salida.mkdir()
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *x, **k: str(salida)))
    c._on_export_unified_dataset()
    datos, _ = catalogo.activo().salidas().libro_del_combate().tablas(next(salida.glob("*.xlsx")))
    acciones: dict[str, list] = {}
    for fila in datos["events"]:
        acciones.setdefault(fila["session_key"], []).append(fila["action"])
    assert acciones == {"A__default__1": ["Gyaku Tsuki", "Mae Geri"],
                        "B__default__1": ["Uraken", "Mawashi Geri"]}
    c.shortcuts.unregister()


def test_si_el_video_del_libro_no_abre_la_lista_no_cambia(tmp_path, monkeypatch):
    catalogo.establecer("karate")
    a = _video(tmp_path, "A.mp4")
    roto = tmp_path / "B.mp4"
    roto.write_bytes(b"no es un video")
    libro = tmp_path / "B_karlos.xlsx"
    catalogo.activo().salidas().libro_del_combate().escribir(
        libro, [_fila("Uraken", 6, 9)], video=str(roto), fps=25.0)
    from karlos_core.controllers.annotation_controller import AnnotationController
    cfg, meta = load_config("karate")
    c = AnnotationController(cfg, meta)
    c._load_sessions_from_folder(str(tmp_path))
    c._on_session_selected(0)
    antes = [(s.video_path, _tecnicas(s.annotations)) for s in c.sessions]
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *x, **k: (str(libro), "")))
    c._cargar_libro_combate()
    assert c._video_path == str(a) and c.active_session_idx == 0
    assert [(s.video_path, _tecnicas(s.annotations)) for s in c.sessions] == antes
    c.shortcuts.unregister()
