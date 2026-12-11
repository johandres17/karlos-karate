from __future__ import annotations

from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox


@pytest.fixture(scope="module", autouse=True)
def qt_app():
    yield QApplication.instance() or QApplication([])


def _accion(atleta="AKA", inicio=100, puntos="YUKO"):
    from karlos_core.models.annotation import Annotation
    return Annotation(athlete=atleta, category="ATTACK", subcategory="HAND TECHNIQUES",
                      technique="Gyaku Tsuki", level="Chudan", score=puntos,
                      f_start=inicio, f_end=inicio + 20)


def test_las_filas_del_dataset_son_las_de_la_hoja(tmp_path):
    from karlos_salidas import libro_combate as libro
    from karlos_core.tests.apoyo_libro import celdas
    sola = libro.preparar([_accion("AO", 400), _accion()], bout_info={"athlete_a_name": "A. Uno", "athlete_b_name": "B. Dos"},
                          video="/v/ID01.mp4", evaluador="obs1")
    otra = libro.preparar([_accion("AO", 50)], video="/v/ID03.mp4", evaluador="otro", ocasion=2)
    libro.crear([sola]).save(tmp_path / "sola.xlsx")
    libro.crear([sola, otra]).save(tmp_path / "dataset.xlsx")
    uno, junto = celdas(tmp_path / "sola.xlsx"), celdas(tmp_path / "dataset.xlsx")
    propias = [f for f in junto["events"] if f["session_key"] == "ID01__obs1__1"]
    assert propias == uno["events"]
    assert [f["start_frame"] for f in propias] == [100, 400]
    assert junto["bouts"][0] == uno["bouts"][0]
    assert junto["bouts"][0]["athlete_a_name"] == "A. Uno"


def test_los_nombres_de_hoja_los_acepta_excel(tmp_path):
    from openpyxl import load_workbook
    from karlos_salidas import libro_combate as libro
    from karlos_core.tests.apoyo_libro import celdas
    largo = "Final [Tatami 1] A:B-C un nombre muy largo"
    sesiones = [libro.preparar([_accion()], video=f"/{c}/{largo}.mp4") for c in ("a", "b")]
    libro.crear(sesiones).save(tmp_path / "d.xlsx")
    nombres = load_workbook(tmp_path / "d.xlsx").sheetnames
    for nombre in nombres:
        assert len(nombre) <= 31
        assert not set(nombre) & set("[]:*?/\\")
    claves = [f["session_key"] for f in celdas(tmp_path / "d.xlsx")["bouts"]]
    assert len(set(claves)) == 2


def test_exportar_dataset_guarda_un_solo_libro(tmp_path, monkeypatch):
    from openpyxl import load_workbook

    from karlos_core import catalogo
    from karlos_core.controllers.anotador.exportacion import ExportacionMixin
    from karlos_core.models.state import FightSession
    sesiones = [
        FightSession(id=0, video_path="/v/ID01.mp4", video_name="ID01.mp4", fps=30.0,
                     status="Completed", bout_metadata={"athlete_a_name": "A. Uno"},
                     annotations=[_accion(), _accion("AO", 400, "NONE")]),
        FightSession(id=1, video_path="/v/ID03.mp4", video_name="ID03.mp4", fps=30.0,
                     status="Completed", bout_metadata={}, annotations=[_accion("AO", 50)]),
        FightSession(id=2, video_path="/v/ID04.mp4", video_name="ID04.mp4", fps=30.0,
                     status="Pending", bout_metadata={}, annotations=[]),
    ]
    guardadas = {"/v/ID01.mp4": {"evaluator_id": "obs1", "occasion": 1,
                                 "fight_start": 30, "fight_end": 5430},
                 "/v/ID03.mp4": {"evaluator_id": "otro", "occasion": 2}}
    avisos = []
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a: str(tmp_path)))
    from karlos_core.utils.i18n import I18n
    listo = I18n().t("dialog.listo_para_exportar", n="2", m="3")
    monkeypatch.setattr(QMessageBox, "question", staticmethod(
        lambda padre, titulo, texto, botones, *a: QMessageBox.Ok if texto == listo else QMessageBox.Yes))
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a: avisos.append(a[1])))
    yo = SimpleNamespace(
        sessions=sesiones, window=SimpleNamespace(set_status_message=avisos.append),
        session_manager=SimpleNamespace(load_session=guardadas.get),
        export_manager=catalogo.activo().salidas().exportador(), _sport_meta={"id": "karate"},
        _i18n=I18n())
    ExportacionMixin._on_export_unified_dataset(yo)

    xlsx = list(tmp_path.glob("KarlosDataset_*.xlsx"))
    assert len(xlsx) == 1 and I18n().t("dialog.export_complete") in avisos
    assert not list(tmp_path.glob("*.csv"))
    from karlos_core.tests.apoyo_libro import celdas
    from karlos_salidas.esquema_libro import HOJAS
    assert load_workbook(xlsx[0]).sheetnames == list(HOJAS)
    datos = celdas(xlsx[0])
    assert [(b["session_key"], b["evaluator_id"], b["occasion"]) for b in datos["bouts"]] == [
        ("ID01__obs1__1", "obs1", 1), ("ID03__otro__2", "otro", 2)]
    assert [(f["session_key"], f["start_frame"]) for f in datos["events"]] == [
        ("ID01__obs1__1", 100), ("ID01__obs1__1", 400), ("ID03__otro__2", 50)]
    assert datos["events"][0]["active_time_s"] == 2.33
