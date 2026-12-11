from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication

from karlos_core import catalogo
from karlos_core.informe_tecnico import resumen, vocabulario
from karlos_core.tests.apoyo_libro import hoja_tecnica as hoja_excel
from karlos_core.models.annotation import Annotation
from karlos_core.utils.merge_utils import guardar_respuestas_extra, parse_combined_level

FPS = 30.0
ASALTOS = [{"asalto": 1, "inicio": 0, "fin": 999}]
DEL_KARATE = ("Jodan", "Chudan", "Tactical context", "Target level", "AKA", "AO")


@pytest.fixture(autouse=True)
def qt():
    QApplication.instance() or QApplication([])
    yield


def _con(deporte, monkeypatch):
    catalogo.establecer(deporte)


def _fila(atleta, tecnica, cadena, score="", cat="ATTACK", sub="", ini=0, fin=1, asalto=1):
    parsed = parse_combined_level(cadena)
    datos = {k: v for k, v in {"stance": parsed.get("stance", ""), "target": parsed.get("target", ""),
                               "action_type": parsed.get("action", ""),
                               "contact": parsed.get("contact", ""),
                               "sanction": parsed.get("sanction", ""),
                               "limb": parsed.get("limb", "")}.items() if v}
    guardar_respuestas_extra(datos, parsed)
    return Annotation(athlete=atleta, category=cat, subcategory=sub, technique=tecnica,
                      level=parsed.get("target", ""), sport_specific_data=datos, score=score,
                      f_start=ini, f_end=fin, duration_s=(fin - ini) / FPS, round=asalto)


def _parada(atleta, tipo, ini, fin, asalto=1):
    return Annotation(athlete=atleta, category="REFEREE STOP", subcategory="REFEREE STOP",
                      technique=f"Referee Stop - {tipo}", f_start=ini, f_end=fin,
                      duration_s=(fin - ini) / FPS, round=asalto)


def _punto_del_rival(atleta, ini, fin, asalto=1):
    from karlos_core.controllers.annotation_flow_controller import puntos_del_gam_jeom
    codigo, rotulo = puntos_del_gam_jeom("Gam-jeom", catalogo.paquete("taekwondo").configuracion()["gam_jeom"])
    return Annotation(athlete=atleta, category="REFEREE STOP", subcategory="Gam-jeom", technique=rotulo,
                      score=codigo, f_start=ini, f_end=fin, duration_s=(fin - ini) / FPS, round=asalto)


def _fase():
    return Annotation(athlete="", category="PHASE", subcategory="PHASE", technique="fighting",
                      f_start=0, f_end=999, duration_s=999 / FPS, round=1)


def _taekwondo():
    return [
        _fila("AKA", "Bandal-chagi", "Action: Direct Attack | Stance: Rear Leg | Sidedness: Right "
              "| Target: Trunk | Contact: Score", "2_PTS", ini=100, fin=130),
        _fila("AKA", "Dollyeo-chagi", "Action: Indirect Attack | Stance: Front Leg | Sidedness: Left "
              "| Target: Head | Contact: NoScore", ini=300, fin=320, asalto=2),
        _fila("AKA", "Dodge", "Action: Dodge", cat="DEFENSE", ini=500, fin=510),
        _fila("AO", "Mireo-chagi", "Action: Cut | Stance: Front Leg | Sidedness: Right "
              "| Target: Trunk | Contact: Score", "2_PTS", cat="DEFENSE", ini=200, fin=230),
        _fila("AO", "Jireugi", "Action: Melee | Sidedness: Right | Target: Trunk | Contact: Foul "
              "| Sanction: Grabbing or Pushing", ini=400, fin=410),
        _parada("AO", "Gam-jeom", 412, 470),
        _punto_del_rival("AKA", 412, 470),
        _parada("AKA", "Kal-yeo", 600, 700, asalto=2),
        _parada("AO", "Kal-yeo", 601, 699, asalto=2),
        _fase(),
    ]


def _boxeo():
    return [
        _fila("AKA", "Jab", "Action: Attack | Target: Head | Contact: Landed", "LANDED", ini=100, fin=110),
        _fila("AKA", "Cross", "Action: Attack | Target: Body | Contact: Blocked", "BLOCKED",
              ini=120, fin=131),
        _fila("AKA", "Lead Hook", "Action: Counterattack | Target: Head | Contact: Missed", "MISSED",
              ini=300, fin=312, asalto=2),
        _fila("AO", "Rear Uppercut", "Action: Counterattack | Target: Body | Contact: Landed", "LANDED",
              ini=140, fin=152),
        _fila("AO", "Slip", "", cat="DEFENSE", ini=101, fin=108),
        _fila("AO", "Feint", "Limb: Upper Limb", cat="TACTICS", ini=200, fin=206),
        _fila("AO", "Holding", "", cat="FOUL", ini=400, fin=420, asalto=2),
        _parada("AO", "Warning", 421, 480, asalto=2),
        _parada("AKA", "Break", 421, 480, asalto=2),
        _parada("AKA", "Break", 600, 640, asalto=2),
        _parada("AO", "Break", 600, 640, asalto=2),
        _fase(),
    ]


def _kickboxing():
    return [
        _fila("AKA", "Jab", "Action: Attack | Stance: Lead | Target: Head | Contact: Scored", "SCORED",
              sub="PUNCHES", ini=100, fin=110),
        _fila("AKA", "Low Kick", "Action: Counter | Stance: Rear | Target: Legs | Leg Zone: Calf "
              "| Contact: Blocked", "BLOCKED", sub="KICKS", ini=120, fin=140),
        _fila("AKA", "Front Knee", "Action: Combination | Stance: Lead | Target: Torso | Contact: Missed",
              "MISSED", sub="KNEES", ini=300, fin=312, asalto=2),
        _fila("AO", "Roundhouse Kick", "Action: Anticipation | Stance: Rear | Target: Head "
              "| Contact: Scored", "SCORED", sub="KICKS", ini=150, fin=170),
        _fila("AO", "Check", "", cat="DEFENSE", sub="DEFENSE", ini=121, fin=139),
        _fila("AO", "Feint", "Limb: Foot", cat="TACTICS", sub="TACTICS", ini=200, fin=206),
        _fila("AO", "Holding", "", cat="FOUL", sub="FOULS", ini=400, fin=420, asalto=2),
        _parada("AO", "Official Warning", 421, 480, asalto=2),
        _parada("AKA", "Break", 421, 480, asalto=2),
        _parada("AO", "Minus Point", 600, 640, asalto=2),
        _parada("AKA", "Knock Down", 700, 760, asalto=2),
        _fase(),
    ]


def _hoja(filas, con_duracion):
    from openpyxl import Workbook
    wb = Workbook()
    hoja_excel(wb.active, filas, con_duracion, catalogo.activo().reglamento.puntos)
    return [list(f) for f in wb.active.iter_rows(values_only=True)]


def test_el_vocabulario_es_el_del_paquete_y_el_del_karate_no_cambia(monkeypatch):
    catalogo.establecer("karate")
    assert vocabulario()["tactica"] == (
        "Tactical context", ("Combination", "Counter", "Anticipation", "Direct"))
    assert vocabulario()["zona"] == ("Target level", ("Jodan", "Chudan", "Gedan"))
    assert vocabulario()["sanciones"] == "Penalties conceded"
    _con("taekwondo", monkeypatch)
    assert vocabulario()["zona"] == ("Strike area", ("Head", "Trunk"))
    _con("box", monkeypatch)
    assert vocabulario()["zona"] == ("Target", ("Head", "Body"))
    _con("kickboxing", monkeypatch)
    assert vocabulario()["tactica"] == ("Tactical context",
                                        ("Attack", "Counter", "Anticipation", "Combination"))
    assert vocabulario()["pierna"] == ("Limb", ("Lead", "Rear"))
    assert vocabulario()["zona"] == ("Target", ("Head", "Torso", "Legs"))


def test_el_resumen_del_taekwondo(monkeypatch):
    _con("taekwondo", monkeypatch)
    puntos = catalogo.activo().reglamento.puntos
    r = resumen(_taekwondo(), con_duracion=False, puntos=puntos)
    chung, hong = r["atletas"]["AKA"], r["atletas"]["AO"]
    assert (chung["acciones"], hong["acciones"]) == (3, 2)
    assert dict(chung["por_tactica"]) == {"Direct Attack": 1, "Indirect Attack": 1, "Dodge": 1}
    assert dict(hong["por_tactica"]) == {"Cut": 1, "Melee": 1}
    assert dict(chung["por_lado"]) == {"Right": 1, "Left": 1}
    assert (chung["puntuadas"], chung["puntos"], hong["puntos"]) == (1, 2, 2)
    assert hong["por_resultado"]["Foul"] == 1 and dict(hong["por_acto"]) == {"Grabbing or Pushing": 1}
    assert dict(chung["por_asalto"]) == {1: 2, 2: 1}
    assert "duracion_media_s" not in chung
    completo = resumen(_taekwondo(), con_duracion=True, puntos=puntos)["atletas"]["AKA"]
    assert completo["duracion_total_s"] == pytest.approx((30 + 20 + 10) / FPS)


def test_el_gam_jeom_se_cuenta_a_quien_lo_recibe_y_su_punto_al_rival(monkeypatch):
    _con("taekwondo", monkeypatch)
    r = resumen(_taekwondo(), False, catalogo.activo().reglamento.puntos)
    chung, hong = r["atletas"]["AKA"], r["atletas"]["AO"]
    assert (chung["sanciones"], hong["sanciones"]) == (0, 1)
    assert (chung["puntos_de_sancion"], hong["puntos_de_sancion"]) == (1, 0)
    assert dict(chung["paradas"]) == {"Referee Stop - Kal-yeo": 1}
    assert dict(hong["paradas"]) == {"Referee Stop - Gam-jeom": 1, "Referee Stop - Kal-yeo": 1}
    filas = _hoja(_taekwondo(), False)
    assert ["Gam-jeom conceded", 0, 1] in filas
    assert ["Points from the opponent's gam-jeom", 1, 0] in filas
    assert ["Points", 2, 2] in filas


def test_la_hoja_del_taekwondo_habla_con_sus_palabras(monkeypatch):
    _con("taekwondo", monkeypatch)
    filas = _hoja(_taekwondo(), False)
    assert filas[0][0] == "Technical-tactical analysis"
    assert ["Tactical action", "Chung", "Hong"] in filas
    assert ["Direct Attack", 1, 0] in filas and ["Cut", 0, 1] in filas
    assert ["Strike area", "Chung", "Hong"] in filas and ["Head", 1, 0] in filas
    assert ["Gam-jeom", 0, 1] in filas
    orden = [f[0] for f in filas]
    assert orden.index("Direct Attack") < orden.index("Indirect Attack") < orden.index("Dodge")


def test_el_resumen_del_boxeo(monkeypatch):
    _con("box", monkeypatch)
    r = resumen(_boxeo(), False, catalogo.activo().reglamento.puntos)
    rojo, azul = r["atletas"]["AKA"], r["atletas"]["AO"]
    assert (rojo["acciones"], azul["acciones"]) == (3, 4)
    assert dict(rojo["por_tactica"]) == {"Attack": 2, "Counterattack": 1}
    assert dict(rojo["por_zona"]) == {"Head": 2, "Body": 1}
    assert dict(rojo["por_resultado"]) == {"Landed": 1, "Blocked": 1, "Missed": 1}
    assert (rojo["puntuadas"], azul["puntuadas"]) == (1, 1)
    assert (rojo["sanciones"], azul["sanciones"]) == (0, 1)
    assert dict(azul["paradas"]) == {"Referee Stop - Warning": 1, "Referee Stop - Break": 1}
    assert dict(rojo["paradas"]) == {"Referee Stop - Break": 2}
    assert dict(azul["por_categoria"]) == {"ATTACK": 1, "DEFENSE": 1, "TACTICS": 1, "FOUL": 1}


def test_la_hoja_del_boxeo_habla_con_sus_palabras(monkeypatch):
    _con("box", monkeypatch)
    filas = _hoja(_boxeo(), False)
    assert ["Punches landed", 1, 1] in filas and ["Warnings", 0, 1] in filas
    assert not any(f and f[0] == "Points" for f in filas)
    assert ["Target", "Red", "Blue"] in filas and ["Head", 2, 0] in filas and ["Body", 1, 1] in filas
    assert ["Outcome", "Red", "Blue"] in filas
    orden = [f[0] for f in filas]
    assert orden.index("Landed") < orden.index("Blocked") < orden.index("Missed")
    assert ["Referee stops", "Red", "Blue"] in filas and ["Referee Stop - Break", 2, 1] in filas
    assert ["Round 1", 2, 3] in filas and ["Round 2", 1, 1] in filas


def test_el_resumen_del_kickboxing(monkeypatch):
    _con("kickboxing", monkeypatch)
    r = resumen(_kickboxing(), False, catalogo.activo().reglamento.puntos)
    rojo, azul = r["atletas"]["AKA"], r["atletas"]["AO"]
    assert (rojo["acciones"], azul["acciones"]) == (3, 4)
    assert dict(rojo["por_tactica"]) == {"Attack": 1, "Counter": 1, "Combination": 1}
    assert dict(rojo["por_pierna"]) == {"Lead": 2, "Rear": 1}
    assert dict(rojo["por_zona"]) == {"Head": 1, "Legs": 1, "Torso": 1}
    assert dict(rojo["por_resultado"]) == {"Scored": 1, "Blocked": 1, "Missed": 1}
    assert (rojo["puntuadas"], rojo["puntos"], azul["puntos"]) == (1, 1, 1)
    assert (rojo["sanciones"], azul["sanciones"]) == (0, 2)
    assert dict(rojo["paradas"]) == {"Referee Stop - Break": 1, "Referee Stop - Knock Down": 1}


def test_la_hoja_del_kickboxing_habla_con_sus_palabras(monkeypatch):
    _con("kickboxing", monkeypatch)
    filas = _hoja(_kickboxing(), False)
    assert ["Techniques scored", 1, 1] in filas and ["Points", 1, 1] in filas
    assert ["Official warnings and minus points", 0, 2] in filas
    assert ["Limb", "Red", "Blue"] in filas and ["Lead", 2, 0] in filas and ["Rear", 1, 1] in filas
    assert ["Target", "Red", "Blue"] in filas and ["Legs", 1, 0] in filas
    orden = [f[0] for f in filas]
    assert orden.index("Attack") < orden.index("Counter") < orden.index("Combination")
    assert orden.index("Scored") < orden.index("Blocked") < orden.index("Missed")
    assert ["Round 1", 2, 3] in filas and ["Round 2", 1, 1] in filas


@pytest.mark.parametrize("deporte, filas", [("taekwondo", _taekwondo), ("box", _boxeo),
                                           ("kickboxing", _kickboxing)])
def test_el_excel_lleva_las_hojas_de_su_analisis(deporte, filas, tmp_path, monkeypatch):
    from openpyxl import load_workbook
    _con(deporte, monkeypatch)
    em = catalogo.paquete(deporte).salidas().exportador()
    em.set_bout_info({"athlete_a_name": "Uno", "athlete_b_name": "Dos"})
    em.set_sport_id(deporte); em.set_fps(FPS); em.set_records(filas())
    em.set_tiempo_movimiento(ASALTOS, [], 2.0, derivar=False)
    em.set_analisis("technical_tactical")
    from karlos_core.tests.test_informe_tecnico import TM, TT, _hojas_con_filas
    from karlos_core.tests.apoyo_libro import celdas
    assert _hojas_con_filas(em.export_xlsx(tmp_path / "tt.xlsx")) >= TT
    assert not _hojas_con_filas(tmp_path / "tt.xlsx") & TM
    em.set_tiempo_movimiento(ASALTOS, [], 2.0, derivar=True)
    em.set_analisis("time_motion")
    assert _hojas_con_filas(em.export_xlsx(tmp_path / "tm.xlsx")) >= {"tm_rounds", "tm_states"}
    assert not _hojas_con_filas(tmp_path / "tm.xlsx") & TT
    em.set_analisis("complete")
    ruta = em.export_xlsx(tmp_path / "c.xlsx")
    assert _hojas_con_filas(ruta) >= TT | {"tm_rounds", "tm_states"}
    datos = celdas(ruta)
    texto = " ".join(str(v) for h in TT for f in datos[h] for v in f.values() if v is not None)
    for palabra in DEL_KARATE:
        assert palabra not in texto.split()


