from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from karlos_core import catalogo
from karlos_kickboxing.guided_tree import ArbolKickboxing
from karlos_kickboxing.kickboxing_config import SPORT_CONFIG

FPS = 30000 / 1001
FOTOGRAMAS = 1200


@pytest.fixture(autouse=True)
def kickboxing():
    catalogo.establecer("kickboxing")
    yield


def recorrer(*claves) -> ArbolKickboxing:
    a = ArbolKickboxing()
    for c in claves:
        a.elegir(c)
    return a


def todos_los_caminos():
    pend, salida = [(ArbolKickboxing(), 0)], []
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


def test_el_kickboxing_trae_su_arbol():
    assert catalogo.asistido_disponible()
    assert isinstance(catalogo.paquete("kickboxing").arbol(), ArbolKickboxing)


def test_la_primera_pregunta_y_sus_diez_opciones():
    paso = ArbolKickboxing().paso_actual()
    assert [k for _, k in paso.opciones] == [
        "golpe", "patada", "rodilla", "K:Foot Sweep", "defensa", "K:Feint", "K:Clinch",
        "falta", "parada", "no_ident"]
    assert [i for i, _ in paso.grupos] == [0, 4, 5, 7]
    assert len(paso.grupos) == 4 and all(r for _, r in paso.grupos)


def test_un_jab_cuesta_cinco_teclas_y_guarda_su_mano():
    a = recorrer("golpe", "K:Jab", "Z:Head", "T:Attack", "R:SCORED")
    assert a.completa and a.profundidad() == (5, 5)
    assert a.resultado() == ("Jab", "Action: Attack | Stance: Lead | Target: Head | Contact: Scored",
                             "ATTACK", "PUNCHES")
    assert a.codigo_de_puntuacion == "SCORED" and a.nivel == "Head" and a.guardia == "Lead"
    cross = recorrer("golpe", "K:Cross", "Z:Torso", "T:Counter", "R:BLOCKED")
    assert cross.completa and "Stance: Rear" in cross.resultado()[1]


def test_el_low_kick_va_a_las_piernas_y_pregunta_la_zona():
    a = recorrer("patada", "K:Low Kick")
    assert a.zona == "Legs"
    assert [k for _, k in a.paso_actual().opciones] == ["L:Lead", "L:Rear"]
    for clave in ("L:Rear", "LZ:Calf", "T:Combination", "R:MISSED"):
        assert not a.completa
        a.elegir(clave)
    assert a.completa and a.profundidad() == (6, 6)
    assert a.resultado() == ("Low Kick", "Action: Combination | Stance: Rear | Target: Legs | "
                             "Leg Zone: Calf | Contact: Missed", "ATTACK", "KICKS")


def test_lo_que_no_pregunta_la_mano_ni_la_zona():
    giro = recorrer("patada", "K:Spinning Back Kick")
    assert [k for _, k in giro.paso_actual().opciones] == ["Z:Head", "Z:Torso"]
    assert giro.lado is None
    barrido = recorrer("K:Foot Sweep")
    assert [k for _, k in barrido.paso_actual().opciones][0] == "T:Attack"
    barrido.elegir("T:Attack")
    barrido.elegir("R:SCORED")
    assert barrido.completa and barrido.profundidad() == (3, 3)
    assert barrido.resultado()[1] == "Action: Attack | Contact: Scored"
    rodilla = recorrer("rodilla", "K:Clinch Knee")
    assert [k for _, k in rodilla.paso_actual().opciones] == ["Z:Head", "Z:Torso", "Z:Legs"]


def test_una_defensa_cuesta_dos_y_una_finta_dos():
    defensa = recorrer("defensa", "K:Leg Catch")
    assert defensa.completa and defensa.profundidad() == (2, 2)
    assert defensa.resultado() == ("Leg Catch", "", "DEFENSE", "DEFENSE")
    finta = recorrer("K:Feint")
    assert not finta.completa
    finta.elegir("M:Body")
    assert finta.completa and finta.resultado() == ("Feint", "Limb: Body", "TACTICS", "TACTICS")
    assert recorrer("K:Clinch").completa


def test_una_falta_cuesta_tres_teclas():
    a = recorrer("falta", "FF:Holding and wrestling")
    assert not a.completa
    a.elegir("K:Grabbing the Leg")
    assert a.completa and a.profundidad() == (3, 3) and not a.es_falta
    assert a.resultado() == ("Grabbing the Leg", "", "FOUL", "FOULS")


def test_ninguna_pregunta_pasa_de_diez_opciones():
    for a, _ in todos_los_caminos():
        b = ArbolKickboxing()
        for clave in a._ruta:
            assert len(b.paso_actual().opciones) <= 10
            b.elegir(clave)


def test_toda_tecnica_falta_y_parada_se_puede_anotar_y_nada_sobra():
    caminos = todos_los_caminos()
    anotables = {a.tecnica for a, _ in caminos if not a.parada}
    configuradas = {t["name"] for g in SPORT_CONFIG["taxonomy"] if g["name"] != "REFEREE"
                    for t in g["techniques"]}
    assert anotables == configuradas
    paradas = {a.parada for a, _ in caminos if a.parada}
    assert paradas == {p["name"] for p in SPORT_CONFIG["referee_stop_types"]}
    for a, _ in caminos:
        assert a.completa


def test_los_finales_son_los_codigos_de_puntuacion():
    finales = {a.codigo_de_puntuacion for a, _ in todos_los_caminos() if a.tactica}
    assert finales == set(SPORT_CONFIG["scoring"])
    for a, _ in todos_los_caminos():
        assert bool(a.final) == (a.resultado()[2] == "ATTACK")


def test_no_identificable_con_su_motivo():
    a = recorrer("no_ident")
    assert not a.completa
    a.elegir("Mot:Occluded")
    assert a.completa and a.no_identificable
    assert a.resultado() == ("Unidentifiable", "Reason: Occluded", "UNIDENTIFIED", "UNIDENTIFIED")


def test_la_parada_es_del_arbitro():
    a = recorrer("parada", "P:Official Warning")
    assert a.completa and a.tipo_de_parada == "Official Warning"
    assert a.resultado()[2:] == ("REFEREE STOP", "REFEREE")


def test_desde_cualquier_camino_se_deshace_hasta_el_principio():
    for a, _ in todos_los_caminos():
        while a.retroceder():
            pass
        assert a == ArbolKickboxing()
    assert not ArbolKickboxing().retroceder()


def test_las_etiquetas_se_traducen_y_los_terminos_no():
    from karlos_core.utils.i18n import I18n
    I18n().set_lang("pt")
    try:
        primero = ArbolKickboxing().paso_actual()
        assert primero.opciones[0][0] == "Soco" and primero.opciones[3][0] == "Foot Sweep"
        golpes = recorrer("golpe").paso_actual()
        assert [e for e, _ in golpes.opciones] == ["Jab", "Cross", "Hook", "Uppercut",
                                                    "Spinning Back Fist"]
    finally:
        I18n().set_lang("pt")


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


@pytest.fixture()
def c(video, tmp_path, monkeypatch):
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
    QApplication.instance() or QApplication([])
    I18n().set_lang("pt")
    copia = tmp_path / video.name
    shutil.copy(video, copia)
    identidad.ajustes().setValue(ANALISIS, "complete")
    cfg, meta = load_config("kickboxing")
    ctl = AnnotationController(cfg, meta)
    ctl.aplicar_modo_inicial()
    ctl.show()
    ctl._poner_analisis_activo("complete")
    ctl.sessions = [FightSession(id=1, video_path=str(copia), video_name=copia.name,
                                 status="Pending", fps=FPS)]
    ctl._on_session_selected(0)
    if not ctl._en_modo_pro():
        ctl._entrar_modo_asistido()
    ctl.video_manager.fight_start = 10
    ctl.video_manager.fight_end = FOTOGRAMAS - 10
    ctl.window.annotation_panel.set_athlete("AKA")
    QApplication.processEvents()
    yield ctl
    ctl.shortcuts.unregister()


def _anotar(c, inicio, fin, claves):
    c.video_manager.goto(inicio)
    c._marcar_inicio()
    for clave in claves:
        c._guia_elegir(clave)
    if c.state_machine.can_select_technique():
        c.video_manager.goto(fin)
        c._marcar_fin()
    QApplication.processEvents()


def test_un_low_kick_llega_a_la_tabla_con_sus_campos(c):
    _anotar(c, 100, 120, ["patada", "K:Low Kick", "L:Rear", "LZ:Inside Thigh", "T:Counter",
                          "R:SCORED"])
    fila = c.window.table_view.records[-1]
    assert (fila.technique, fila.level, fila.score, fila.category, fila.subcategory) == (
        "Low Kick", "Legs", "SCORED", "ATTACK", "KICKS")
    datos = fila.sport_specific_data
    assert (datos["stance"], datos["target"], datos["action_type"], datos["contact"],
            datos["q:Leg Zone"]) == ("Rear", "Legs", "Counter", "Scored", "Inside Thigh")
    assert "ring_zone" not in datos
    assert catalogo.activo().reglamento.puntos(fila.score) == 1


def test_un_jab_lleva_su_mano_y_una_finta_su_miembro(c):
    _anotar(c, 200, 210, ["golpe", "K:Jab", "Z:Head", "T:Attack", "R:BLOCKED"])
    jab = c.window.table_view.records[-1]
    assert (jab.technique, jab.sport_specific_data["stance"], jab.score) == ("Jab", "Lead", "BLOCKED")
    _anotar(c, 300, 306, ["K:Feint", "M:Hand"])
    finta = c.window.table_view.records[-1]
    assert (finta.technique, finta.level, finta.category) == ("Feint", "Hand", "TACTICS")


def test_el_aviso_oficial_sube_la_escalera(c):
    _anotar(c, 400, 460, ["parada", "P:Official Warning"])
    parada = c.window.table_view.records[-1]
    assert parada.category == "REFEREE STOP" and parada.technique == "Referee Stop - Official Warning"
    assert catalogo.activo().es_sancion(parada)


def test_una_falta_es_una_fila_de_falta(c):
    _anotar(c, 500, 510, ["falta", "FF:Illegal strike", "K:Elbow Attack"])
    fila = c.window.table_view.records[-1]
    assert (fila.technique, fila.category, fila.subcategory) == ("Elbow Attack", "FOUL", "FOULS")


def test_en_el_tiempo_movimiento_se_marcan_las_fases(c):
    c._poner_analisis_activo("time_motion")
    c._aplicar_analisis()
    QApplication.processEvents()
    c.video_manager.goto(90)
    c._on_fight_start_with_ui()
    c.video_manager.goto(100); c._marcar_fase("fighting")
    c.video_manager.goto(250); c._marcar_fase("non_fighting")
    c.video_manager.goto(400); c._marcar_fase("stoppage")
    assert c._fases.marcas == [(100, "fighting"), (250, "non_fighting"), (400, "stoppage")]
    assert {r.category for r in c.window.table_view.records} == {"PHASE"}


def test_el_kickboxing_abre_el_integrado():
    assert catalogo.paquete("kickboxing").tiempo_movimiento()["default_analysis"] == "complete"
