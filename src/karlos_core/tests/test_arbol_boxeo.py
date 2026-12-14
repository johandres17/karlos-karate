from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from karlos_boxing.boxing_config import SPORT_CONFIG
from karlos_boxing.guided_tree import ArbolBoxeo
from karlos_core import catalogo


@pytest.fixture(autouse=True)
def boxeo():
    catalogo.establecer("box")
    yield


def recorrer(*claves) -> ArbolBoxeo:
    a = ArbolBoxeo()
    for c in claves:
        a.elegir(c)
    return a


def todos_los_caminos():
    pend, salida = [(ArbolBoxeo(), 0)], []
    while pend:
        a, n = pend.pop()
        paso = a.paso_actual()
        if paso is None:
            salida.append((a, n))
            continue
        for _, clave in paso.opciones:
            b = a.copiar()
            b.elegir(clave)
            pend.append((b, n + 1))
    return salida


def test_el_boxeo_trae_su_arbol():
    assert catalogo.asistido_disponible()
    assert isinstance(catalogo.paquete("box").arbol(), ArbolBoxeo)


def test_la_primera_pregunta_es_la_accion():
    primer_paso = ArbolBoxeo().paso_actual()
    claves_accion = [k for _, k in primer_paso.opciones]
    assert claves_accion == ["T:Attack", "T:Counterattack", "K:Block", "K:Parry",
                             "K:Slip", "K:Weave", "K:Footwork", "K:Feint", "otra", "no_ident"]
    assert ArbolBoxeo().profundidad() == (1, 4)
    with pytest.raises(ValueError):
        ArbolBoxeo().resultado()


def test_un_golpe_cuesta_cuatro_teclas():
    a = recorrer("T:Attack", "K:Jab", "Z:Head", "R:LANDED")
    assert a.completa and a.profundidad() == (4, 4)
    assert a.resultado() == ("Jab", "Action: Attack | Target: Head | Contact: Landed",
                             "ATTACK", "PUNCHES")
    assert a.codigo_de_puntuacion == "LANDED"


def test_una_defensa_cuesta_una_y_una_finta_dos():
    defensa = recorrer("K:Slip")
    assert defensa.completa and defensa.profundidad() == (1, 1)
    finta = recorrer("K:Feint")
    assert not finta.completa
    finta.elegir("M:Lower Limb")
    assert finta.completa and finta.profundidad() == (2, 2)
    assert finta.resultado()[1] == "Limb: Lower Limb"


def test_ninguna_accion_pasa_de_tres_preguntas_salvo_el_golpe():
    for a, n in todos_los_caminos():
        limite = 4 if a.tactica else 3
        assert n <= limite


def test_ninguna_pregunta_pasa_de_diez_opciones():
    for a, _ in todos_los_caminos():
        b = ArbolBoxeo()
        for clave in a._ruta:
            assert len(b.paso_actual().opciones) <= 10
            b.elegir(clave)


def test_toda_tecnica_del_boxeo_se_puede_anotar():
    anotables = {a.tecnica for a, _ in todos_los_caminos()}
    for grupo in SPORT_CONFIG["taxonomy"]:
        if grupo["name"] == "REFEREE":
            continue
        for tecnica in grupo["techniques"]:
            assert tecnica["name"] in anotables
    paradas = {a.parada for a, _ in todos_los_caminos() if a.parada}
    assert paradas == {p["name"] for p in SPORT_CONFIG["referee_stop_types"]}


def test_los_tres_resultados_son_los_codigos_de_la_configuracion():
    finales = {a.codigo_de_puntuacion for a, _ in todos_los_caminos() if a.tactica}
    assert finales == set(SPORT_CONFIG["scoring"])


def test_no_identificable_con_su_motivo():
    a = recorrer("no_ident")
    assert not a.completa
    a.elegir("Mot:Referee")
    assert a.completa and a.no_identificable
    assert a.resultado() == ("Unidentifiable", "Reason: Referee", "UNIDENTIFIED", "UNIDENTIFIED")


def test_la_parada_es_una_intervencion_del_arbitro():
    a = recorrer("otra", "parada", "P:Warning")
    assert a.completa and a.tipo_de_parada == "Warning"
    assert a.resultado()[2] == "REFEREE STOP"


def test_desde_cualquier_camino_se_deshace_hasta_el_principio():
    for a, _ in todos_los_caminos():
        while a.retroceder():
            pass
        assert a == ArbolBoxeo()


_VIDEOS = Path(os.environ.get("KARLOS_VIDEOS", "/nonexistent/karlos_videos"))
VIDEO = next(iter(sorted(_VIDEOS.glob("ID25_*.mp4"))), _VIDEOS / "ID25.mp4")


@pytest.fixture()
def c(monkeypatch):
    if not VIDEO.exists():
        pytest.skip("sin los vídeos")
    from karlos_core.controllers.annotation_controller import AnnotationController
    from karlos_core.utils.config_loader import load_config
    from karlos_core.utils.i18n import I18n
    monkeypatch.setattr(QMessageBox, "question",
                        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))
    QApplication.instance() or QApplication([])
    I18n().set_lang("pt")
    cfg, meta = load_config("box")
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
    return ctl


def _anotar(c, inicio, fin, claves):
    c.video_manager.goto(inicio)
    c._marcar_inicio()
    for clave in claves:
        c._guia_elegir(clave)
    c.video_manager.goto(fin)
    c._marcar_fin()
    QApplication.processEvents()


def test_un_golpe_contestado_llega_a_la_tabla_con_su_resultado(c):
    _anotar(c, 1000, 1010, ["T:Counterattack", "K:Rear Hook", "Z:Body", "R:BLOCKED"])
    fila = c.window.table_view.records[-1]
    assert (fila.technique, fila.level, fila.score) == ("Rear Hook", "Body", "BLOCKED")
    assert fila.sport_specific_data["action_type"] == "Counterattack"
    assert fila.sport_specific_data["contact"] == "Blocked"
    assert "ring_zone" not in fila.sport_specific_data


def test_un_golpe_conectado_suma_en_el_contador(c):
    _anotar(c, 1100, 1110, ["T:Attack", "K:Jab", "Z:Head", "R:LANDED"])
    fila = c.window.table_view.records[-1]
    assert fila.score == "LANDED"
    assert catalogo.activo().reglamento.puntos(fila.score) == 1
    assert "ring_zone" not in fila.sport_specific_data


def test_el_aviso_del_arbol_sube_la_escalera(c):
    _anotar(c, 2000, 2060, ["otra", "parada", "P:Warning"])
    parada = c.window.table_view.records[-1]
    assert parada.category == "REFEREE STOP" and "Warning" in parada.technique
    assert catalogo.activo().es_sancion(parada)


def test_el_boxeo_trae_los_tres_analisis_y_abre_el_integrado():
    assert catalogo.paquete("box").tiempo_movimiento()["default_analysis"] == "complete"


def test_al_inicio_se_elige_uno_de_los_tres_analisis(monkeypatch):
    from karlos_core.views import dialogo_analisis as D
    QApplication.instance() or QApplication([])
    monkeypatch.setattr(D.DialogoAnalisis, "exec", lambda self: D.QDialog.DialogCode.Accepted)
    from karlos_core.utils.config_loader import load_config
    cfg, _ = load_config("box")
    D.identidad.ajustes().setValue(D.ANALISIS, D.COMPLETO)
    assert D.elegir_al_inicio(cfg.colors) == D.COMPLETO
    D.identidad.ajustes().setValue(D.ANALISIS, D.TIEMPO_MOVIMIENTO)
    assert D.elegir_al_inicio(cfg.colors) == D.TIEMPO_MOVIMIENTO
    D.identidad.ajustes().remove(D.ANALISIS)


def test_la_anotacion_guiada_sigue_abierta_al_volver_a_entrar(c):
    assert c._en_modo_pro()
    c._entrar_modo_asistido()
    assert c._en_modo_pro()


def test_en_el_tiempo_movimiento_se_marcan_las_fases_del_boxeo(c):
    c._poner_analisis_activo("time_motion")
    c._aplicar_analisis()
    QApplication.processEvents()
    c.video_manager.goto(900)
    c._on_fight_start_with_ui()
    c.video_manager.goto(1000); c._marcar_fase("fighting")
    c.video_manager.goto(1150); c._marcar_fase("non_fighting")
    c.video_manager.goto(1300); c._marcar_fase("stoppage")
    assert c._fases.marcas == [(1000, "fighting"), (1150, "non_fighting"), (1300, "stoppage")]
    assert {r.category for r in c.window.table_view.records} == {"PHASE"}


@pytest.mark.parametrize("zona", [None, "", "Center", "Mid", "Ropes"])
def test_un_registro_anterior_conserva_la_zona_al_abrir_editar_guardar_y_exportar(zona, tmp_path):
    import csv
    import io
    import json
    from dataclasses import asdict

    from openpyxl import load_workbook

    from karlos_core.controllers.session_manager import SessionManager
    from karlos_core.models.annotation import Annotation
    from karlos_core.utils.config_loader import load_config
    from karlos_core.views.edit_annotation_popup import EditAnnotationPopup
    from karlos_core.tests import apoyo_libro as libro_combate

    QApplication.instance() or QApplication([])
    datos = {"action_type": "Attack", "target": "Head", "contact": "Landed"}
    if zona is not None:
        datos["ring_zone"] = zona
    antiguas = [Annotation(athlete="AKA", category="ATTACK", subcategory="PUNCHES",
                           technique="Jab", level="Head", score="LANDED", f_start=10, f_end=20,
                           duration_s=1 / 3, sport_specific_data=datos),
                Annotation(athlete="AO", category="DEFENSE", subcategory="EVASIONS & FOOTWORK",
                           technique="Slip", f_start=30, f_end=40, duration_s=1 / 3)]
    video = str(tmp_path / "antiguo.mp4")
    ruta = SessionManager._session_path(video)
    ruta.parent.mkdir()
    ruta.write_text(json.dumps({"version": "1.0", "deporte": "box",
                                "annotations": [asdict(f) for f in antiguas]}))
    gestor = SessionManager()
    abiertas = [gestor.annotation_from_dict(f) for f in gestor.load_session(video)["annotations"]]
    assert abiertas == antiguas
    configuracion, _ = load_config("box")
    dialogo = EditAnnotationPopup(abiertas[0], configuracion, configuracion.colors, sport_id="box")
    dialogo._notes_edit.setPlainText("revisada")
    dialogo._on_save()
    assert dialogo.edited.notes == "revisada"
    assert dialogo.edited.sport_specific_data == datos
    abiertas[0] = dialogo.edited
    gestor.save_session(video, {}, 0, 100, abiertas)
    guardadas = [gestor.annotation_from_dict(f) for f in gestor.load_session(video)["annotations"]]
    assert guardadas == abiertas
    ruta_libro = tmp_path / "antiguo.xlsx"
    libro_combate.escribir(ruta_libro, guardadas, fps=30, fight_start=0, fight_end=100)
    tabla = libro_combate.celdas(ruta_libro)["events"]
    assert ("ring_zone" in tabla[0]) == bool(zona)
    if zona:
        assert [f["ring_zone"] for f in tabla] == [zona, None]
    _, leidas = libro_combate.leer(ruta_libro)
    assert [f.sport_specific_data.get("ring_zone") for f in leidas] == [zona or None, None]
    vuelta = libro_combate.componer(leidas, fps=30, fight_start=0, fight_end=100)
    assert ("ring_zone" in vuelta["events"][0]) == bool(zona)
    assert vuelta["events"] == tabla
    exportador = catalogo.activo().salidas().exportador()
    exportador.set_records(leidas)
    exportador.set_sport_id("box")
    exportador.set_fight_info(0, 100, 100 / 30)
    destino = tmp_path / "exportado.xlsx"
    exportador.export_xlsx(destino, force=True)
    dados = libro_combate.celdas(destino)
    assert ("ring_zone" in dados["events"][0]) == bool(zona)
    if zona:
        assert [f["ring_zone"] for f in dados["events"]] == [zona, None]
    for nombre, filas in dados.items():
        if nombre not in ("events", "dictionary"):
            assert all("ring_zone" not in str(v) for f in filas for v in f.values())
