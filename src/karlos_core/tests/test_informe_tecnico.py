from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication

from karlos_core import catalogo
from karlos_core.informe_tecnico import dimensiones, resumen
from karlos_core.tests.apoyo_libro import hoja_tecnica as hoja_excel
from karlos_core.models.annotation import Annotation

FPS = 30.0
ASALTOS = [{"asalto": 1, "inicio": 0, "fin": 999}]


@pytest.fixture(autouse=True)
def qt():
    QApplication.instance() or QApplication([])
    catalogo.establecer("karate")
    yield


def _fila(atleta, tecnica, sub, cat="ATTACK", ini=0, fin=10, score="", datos=None, nivel=""):
    return Annotation(athlete=atleta, category=cat, subcategory=sub, technique=tecnica, level=nivel,
                      score=score, f_start=ini, f_end=fin, duration_s=(fin - ini) / FPS,
                      sport_specific_data=datos or {})


def _acciones():
    return [
        _fila("AKA", "Gyaku Tsuki", "HAND TECHNIQUES", score="YUKO", ini=100, fin=115, nivel="Chudan",
              datos={"stance": "Rear", "target": "Chudan", "action_type": "Direct", "contact": "Score"}),
        _fila("AKA", "Kizami Mawashi Geri", "KICK TECHNIQUES", ini=300, fin=320, nivel="Jodan",
              datos={"stance": "Lead", "target": "Jodan", "action_type": "Counter", "contact": "NoScore"}),
        _fila("AO", "Dodge", "DEFENSE", cat="DEFENSE", ini=200, fin=206),
        _fila("AO", "Upper Feint", "TACTICS", cat="TACTICS", ini=400, fin=410),
        Annotation(athlete="AKA", category="REFEREE STOP", subcategory="REFEREE STOP",
                   technique="Referee", f_start=600, f_end=700, duration_s=100 / FPS),
    ]


def test_las_dimensiones_salen_de_los_campos_de_la_fila():
    assert dimensiones(_acciones()[0]) == {"Action": "Direct", "Stance": "Rear",
                                           "Target": "Chudan", "Contact": "Score"}


def test_el_resumen_cuenta_por_competidor_y_no_cuenta_paradas():
    r = resumen(_acciones(), True, catalogo.activo().reglamento.puntos)
    aka, ao = r["atletas"]["AKA"], r["atletas"]["AO"]
    assert (aka["acciones"], aka["puntuadas"], aka["puntos"]) == (2, 1, 1)
    assert (ao["acciones"], ao["puntuadas"], ao["puntos"]) == (2, 0, 0)
    assert dict(aka["por_tactica"]) == {"Direct": 1, "Counter": 1}
    assert dict(aka["paradas"]) == {"Referee": 1} and not ao["paradas"]
    assert aka["duracion_media_s"] == pytest.approx((15 + 20) / 2 / FPS)


def _con_faltas_y_paradas():
    def parada(atleta, ini, fin):
        return Annotation(athlete=atleta, category="REFEREE STOP", subcategory="MATCH STATES",
                          technique="Referee", f_start=ini, f_end=fin, duration_s=(fin - ini) / FPS)
    return _acciones()[:4] + [
        _fila("AKA", "CHUI-1", "Passivity", cat="PENALTY", ini=500, fin=500),
        _fila("AKA", "CHUI-2", "Jogai", cat="PENALTY", ini=800, fin=800),
        _fila("AO", "CHUI-1", "Passivity", cat="PENALTY", ini=505, fin=505),
        _fila("AO", "Gyaku Tsuki", "HAND TECHNIQUES", ini=900, fin=915, score="FOUL",
              datos={"contact": "Foul", "sanction": "Contact"}),
        parada("AKA", 600, 700), parada("AO", 602, 705),
        parada("AKA", 1000, 1100), parada("AO", 1001, 1099),
    ]


def test_las_faltas_concedidas_cuentan_las_anotaciones_de_falta():
    r = resumen(_con_faltas_y_paradas(), True, catalogo.activo().reglamento.puntos)
    assert (r["atletas"]["AKA"]["sanciones"], r["atletas"]["AO"]["sanciones"]) == (2, 2)
    from openpyxl import Workbook
    wb = Workbook()
    hoja_excel(wb.active, _con_faltas_y_paradas(), True, catalogo.activo().reglamento.puntos)
    filas = [list(f) for f in wb.active.iter_rows(values_only=True)]
    assert ["Penalties conceded", 2, 2] in filas
    assert ["PENALTY", 2, 1] in filas


def test_las_paradas_van_por_atleta_sin_sumar_las_dos_pasadas():
    from openpyxl import Workbook
    wb = Workbook()
    hoja_excel(wb.active, _con_faltas_y_paradas(), True, catalogo.activo().reglamento.puntos)
    filas = [list(f) for f in wb.active.iter_rows(values_only=True)]
    assert ["Referee stops", "AKA", "AO"] in filas
    assert ["Referee", 2, 2] in filas


def test_la_hoja_de_excel_lleva_las_tablas_del_karate():
    from openpyxl import Workbook
    wb = Workbook()
    hoja_excel(wb.active, _acciones(), False, catalogo.activo().reglamento.puntos)
    filas = [list(f) for f in wb.active.iter_rows(values_only=True)]
    assert filas[0][0] == "Technical-tactical analysis"
    assert ["Tactical context", "AKA", "AO"] in filas
    assert ["Target level", "AKA", "AO"] in filas and ["Jodan", 1, 0] in filas
    assert ["Outcome", "AKA", "AO"] in filas and ["Scored", 1, 0] in filas
    assert not any(f and f[0] == "Mean action duration (s)" for f in filas)


def test_el_excel_lleva_las_hojas_de_su_analisis(tmp_path):
    from openpyxl import load_workbook
    em = catalogo.activo().salidas().exportador()
    em.set_bout_info({"athlete_a_name": "Uno", "athlete_b_name": "Dos"})
    em.set_sport_id("karate"); em.set_fps(FPS); em.set_records(_acciones())
    em.set_tiempo_movimiento(ASALTOS, [], 2.0, derivar=False)
    em.set_analisis("technical_tactical")
    assert _hojas_con_filas(em.export_xlsx(tmp_path / "tt.xlsx")) >= {"tt_summary", "tt_counts"}
    assert not _hojas_con_filas(tmp_path / "tt.xlsx") & TM
    em.set_tiempo_movimiento(ASALTOS, [], 2.0, derivar=True)
    em.set_analisis("time_motion")
    assert _hojas_con_filas(em.export_xlsx(tmp_path / "tm.xlsx")) >= {"tm_rounds", "tm_states"}
    assert not _hojas_con_filas(tmp_path / "tm.xlsx") & TT
    em.set_analisis("complete")
    assert _hojas_con_filas(em.export_xlsx(tmp_path / "c.xlsx")) >= TT | {"tm_rounds", "tm_states"}


TT = {"tt_summary", "tt_counts"}
TM = {"tm_rounds", "tm_states", "tm_intervals"}


def _hojas_con_filas(ruta):
    from karlos_core.tests.apoyo_libro import celdas
    from karlos_salidas.esquema_libro import HOJAS
    from openpyxl import load_workbook
    assert load_workbook(ruta).sheetnames == list(HOJAS)
    return {h for h, filas in celdas(ruta).items() if filas}
