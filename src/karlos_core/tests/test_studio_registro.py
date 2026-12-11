from __future__ import annotations

import json

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from karlos_core import catalogo
from karlos_libre import almacen
from karlos_libre import protocolo as pr
from karlos_libre.studio import STUDIO

FPS = 30.0
FOTOGRAMAS = 900


@pytest.fixture(autouse=True)
def libre(tmp_path, monkeypatch):
    destino = tmp_path / "protocols"
    destino.mkdir()
    monkeypatch.setattr(almacen, "carpeta", lambda: destino)
    estado = catalogo.CATALOGO.estado()
    STUDIO.activar(pr.ejemplo())
    catalogo.establecer("custom")
    yield
    catalogo.CATALOGO.reponer(estado)


def _otro():
    p = pr.ejemplo()
    p["stops"] = ["Break", "Time"]
    return pr.con_huella(p)


@pytest.fixture(scope="module")
def video(tmp_path_factory):
    import cv2
    import numpy as np
    ruta = tmp_path_factory.mktemp("video") / "combate.mp4"
    escritor = cv2.VideoWriter(str(ruta), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (64, 48))
    for i in range(FOTOGRAMAS):
        escritor.write(np.full((48, 64, 3), i % 255, dtype=np.uint8))
    escritor.release()
    return ruta


def _controlador(video, tmp_path, monkeypatch, analisis):
    import shutil

    from karlos_core import identidad
    from karlos_core.controllers.annotation_controller import AnnotationController
    from karlos_core.models.state import FightSession
    from karlos_core.utils.config_loader import load_config
    from karlos_core.utils.i18n import I18n
    from karlos_core.views.dialogo_analisis import ANALISIS
    monkeypatch.setattr(QMessageBox, "question",
                        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: None))
    I18n().set_lang("pt")
    copia = tmp_path / video.name
    if not copia.exists():
        shutil.copy(video, copia)
    identidad.ajustes().setValue(ANALISIS, analisis)
    cfg, meta = load_config("custom")
    ctl = AnnotationController(cfg, meta)
    ctl.aplicar_modo_inicial()
    ctl.show()
    ctl._poner_analisis_activo(analisis)
    ctl.sessions = [FightSession(id=1, video_path=str(copia), video_name=copia.name,
                                 status="Pending", fps=FPS)]
    ctl._on_session_selected(0)
    ctl.window.annotation_panel.set_athlete("AKA")
    QApplication.processEvents()
    return ctl


def _anotar(c, inicio, fin, claves):
    c.video_manager.goto(inicio)
    c._marcar_inicio()
    for clave in claves:
        c._guia_elegir(clave)
    if c.state_machine.can_select_technique():
        c.video_manager.goto(fin)
        c._marcar_fin()
    QApplication.processEvents()


def _acciones(c):
    return [r for r in c.window.table_view.records if r.category != "PHASE"]


@pytest.mark.parametrize("analisis", ["complete", "technical_tactical"])
def test_una_accion_llega_a_la_tabla_con_sus_respuestas(video, tmp_path, monkeypatch, analisis):
    c = _controlador(video, tmp_path, monkeypatch, analisis)
    try:
        c.video_manager.fight_start = 10
        c.video_manager.fight_end = FOTOGRAMAS - 10
        _anotar(c, 100, 120, ["action=attack", "side=left", "result=scored"])
        _anotar(c, 200, 215, ["action=defence", "side=right"])
        _anotar(c, 300, 360, ["parada", "P:Break"])
        filas = _acciones(c)
        ataque, defensa, parada = filas[-3:]
        assert (ataque.technique, ataque.category, ataque.score) == ("Attack", "ATTACK", "Scored")
        assert ataque.sport_specific_data == {"q:side": "Left", "q:result": "Scored"}
        assert defensa.sport_specific_data == {"q:side": "Right"}
        assert defensa.category == "DEFENSE"
        assert parada.category == "REFEREE STOP" and parada.technique.endswith("Break")
        assert catalogo.activo().reglamento.puntos(ataque.score) == 1
        c._save_session()
        guardada = c.session_manager._session_path(c._video_path, c._active_evaluator_id(),
                                                   c._active_occasion())
        datos = json.loads(guardada.read_text(encoding="utf-8"))
        assert datos["deporte"] == "custom"
        assert datos["protocolo"] == pr.ejemplo()
        assert almacen.esta_usado(pr.ejemplo())
        from karlos_core.controllers.session_manager import SessionManager
        assert SessionManager.deporte_ajeno(guardada) is None
        STUDIO.activar(_otro())
        assert SessionManager.deporte_ajeno(guardada) == "custom"
        assert SessionManager.protocolo_de_ruta(guardada)["fingerprint"] == pr.ejemplo()["fingerprint"]
    finally:
        c.shortcuts.unregister()


def test_en_el_tiempo_movimiento_se_marcan_los_cuatro_estados(video, tmp_path, monkeypatch):
    c = _controlador(video, tmp_path, monkeypatch, "time_motion")
    try:
        c.video_manager.goto(90)
        c._on_fight_start_with_ui()
        for frame, estado in ((100, "fighting"), (250, "non_fighting"), (400, "stoppage"),
                              (500, "unobservable")):
            c.video_manager.goto(frame)
            c._marcar_fase(estado)
        assert [e for _f, e in c._fases.marcas] == ["fighting", "non_fighting", "stoppage",
                                                     "unobservable"]
        assert {r.category for r in c.window.table_view.records} == {"PHASE"}
    finally:
        c.shortcuts.unregister()


def _filas():
    from karlos_core.models.annotation import Annotation
    return [
        Annotation(athlete="AKA", category="ATTACK", subcategory="", technique="Attack", score="Scored",
                   f_start=100, f_end=120, round=1,
                   sport_specific_data={"q:side": "Left", "q:result": "Scored"}),
        Annotation(athlete="AO", category="DEFENSE", subcategory="", technique="Defence", score="NONE",
                   f_start=130, f_end=140, round=1, sport_specific_data={"q:side": "Right"}),
    ]


def test_el_libro_lleva_el_protocolo_y_sus_columnas_y_vuelve_igual(tmp_path):
    libro_combate = catalogo.activo().salidas().libro_del_combate()
    ruta = tmp_path / "combate.xlsx"
    libro_combate.escribir(ruta, _filas(), video="combate.mp4", fps=FPS, fight_start=10,
                         fight_end=800)
    from karlos_core.tests.apoyo_libro import celdas
    datos = celdas(ruta)
    huella = pr.ejemplo()["fingerprint"]
    about = {f["property"]: f["value"] for f in datos["about"]}
    assert about["sport"] == "custom" and about["protocol_hash"] == huella
    assert about["protocol_name"] == "Example protocol" and about["protocol_version"] == "1"
    fuentes = {f["source"]: f["column"] for f in datos["dictionary"] if f["sheet"] == "events" and f["source"]}
    assert (fuentes["q:side"], fuentes["q:result"]) == ("q_side", "q_result")
    assert [(f["q_side"], f["q_result"]) for f in datos["events"]] == [("Left", "Scored"), ("Right", None)]
    assert not list(tmp_path.glob("*.protocol.json"))
    texto = "\n".join(f["json_line"] for f in sorted(datos["protocol"], key=lambda f: f["line_n"]))
    assert pr.de_json(texto)["fingerprint"] == huella
    _bout, leidas = libro_combate.leer(ruta)
    assert [(f.technique, f.score, f.sport_specific_data) for f in leidas] == [
        (f.technique, f.score, f.sport_specific_data) for f in _filas()]


def test_un_libro_de_otro_protocolo_se_rechaza_y_se_encuentra_el_suyo(tmp_path):
    libro_combate = catalogo.activo().salidas().libro_del_combate()
    ruta = tmp_path / "combate.xlsx"
    libro_combate.escribir(ruta, _filas(), video="combate.mp4", fps=FPS)
    STUDIO.activar(_otro())
    with pytest.raises(libro_combate.OtroProtocolo) as error:
        libro_combate.leer(ruta)
    assert error.value.huella == pr.ejemplo()["fingerprint"]
    assert STUDIO.buscar(error.value.huella) is None
    encontrado = pr.de_json(json.dumps(error.value.protocolo))
    assert encontrado == pr.ejemplo()
    instalado = STUDIO.instalar(encontrado)
    assert STUDIO.buscar(error.value.huella)["fingerprint"] == instalado["fingerprint"]
    STUDIO.activar(instalado)
    assert len(libro_combate.leer(ruta)[1]) == 2


def test_un_csv_de_otro_deporte_no_se_lee_con_un_protocolo(tmp_path):
    libro_combate = catalogo.activo().salidas().libro_del_combate()
    ruta = tmp_path / "combate.xlsx"
    libro_combate.escribir(ruta, _filas(), video="combate.mp4", fps=FPS)
    catalogo.establecer("kickboxing")
    with pytest.raises(ValueError):
        libro_combate.leer(ruta)


def test_el_xlsx_declara_el_protocolo(tmp_path):
    from openpyxl import load_workbook

    from karlos_salidas.export_manager import ExportManager
    em = ExportManager()
    em.set_records(_filas())
    em.set_sport_id("custom")
    destino = tmp_path / "combate.xlsx"
    em.export_xlsx(destino, force=True)
    hoja = load_workbook(destino)["about"]
    valores = {fila[0]: fila[1] for fila in hoja.iter_rows(values_only=True) if fila and fila[0]}
    assert valores["protocol_name"] == "Example protocol"
    assert str(valores["protocol_version"]) == "1"
    assert valores["protocol_hash"] == pr.ejemplo()["fingerprint"]
