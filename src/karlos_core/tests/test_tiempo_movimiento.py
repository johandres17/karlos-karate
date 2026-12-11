from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication

from karlos_core import catalogo
from karlos_core.models.annotation import Annotation
from karlos_core.utils.config_loader import load_config

FPS = 30.0
ASALTOS = [{"asalto": 1, "inicio": 0, "fin": 3599}, {"asalto": 2, "inicio": 4000, "fin": 7599},
           {"asalto": 3, "inicio": None, "fin": None}]
FASES = [{"fotograma": 0, "fase": "non_fighting", "atleta": "AKA"},
         {"fotograma": 300, "fase": "fighting", "atleta": "AKA"},
         {"fotograma": 600, "fase": "non_fighting", "atleta": "AKA"},
         {"fotograma": 1200, "fase": "stoppage", "atleta": "AKA"},
         {"fotograma": 1500, "fase": "non_fighting", "atleta": "AKA"}]


def _acciones():
    return [
        Annotation(athlete="AKA", category="ATTACK", subcategory="CIRCULAR KICKS",
                   technique="Bandal-chagi", level="Head", score="3_PTS", f_start=300, f_end=330,
                   duration_s=1.0, round=1),
        Annotation(athlete="AO", category="DEFENSE", subcategory="DEFENSE", technique="Dodge",
                   f_start=340, f_end=360, duration_s=0.7, round=1),
        Annotation(athlete="AKA", category="REFEREE STOP", subcategory="REFEREE STOP",
                   technique="Referee Stop - Kal-yeo", f_start=1200, f_end=1500,
                   duration_s=10.0, round=1),
        Annotation(athlete="AO", category="ATTACK", subcategory="LINEAR KICKS",
                   technique="Yeop-chagi", level="Trunk", score="NO_PT", f_start=4500, f_end=4530,
                   duration_s=1.0, round=2),
    ]


@pytest.fixture(autouse=True)
def qt():
    QApplication.instance() or QApplication([])
    yield
    from karlos_core import identidad
    from karlos_core.views.dialogo_analisis import ANALISIS
    identidad.ajustes().remove(ANALISIS)
    catalogo.establecer("karate")


def test_los_dos_deportes_hacen_tiempo_movimiento_con_sus_propios_estados():
    tkd = catalogo.paquete("taekwondo").tiempo_movimiento()
    assert tkd["gap_s"] == 2.0
    assert [v for _t, v in tkd["analyses"]] == ["technical_tactical", "time_motion", "complete"]
    assert tkd["phases"] == ["fighting", "non_fighting", "stoppage"]
    assert tkd["letters"] == ["C", "V", "H"]

    kar = catalogo.paquete("karate").tiempo_movimiento()
    assert kar is not None
    assert kar["phases"] == ["fighting", "non_fighting", "stoppage", "unobservable"]
    assert kar["letters"] == []
    assert [v for _t, v in kar["analyses"]] == ["technical_tactical", "time_motion", "complete"]

    from karlos_core.tiempo_movimiento import (estados_activos, letras_de_fase,
                                               rotulo_de_fase, teclas_de_fase)
    catalogo.establecer("karate")
    assert teclas_de_fase() == {"1": "fighting", "2": "non_fighting",
                                "3": "stoppage", "4": "unobservable"}
    assert letras_de_fase() == ()
    assert rotulo_de_fase("non_fighting") == "preparatory"
    catalogo.establecer("taekwondo")
    assert teclas_de_fase() == {"1": "fighting", "2": "non_fighting", "3": "stoppage"}
    assert letras_de_fase() == (("C", "fighting"), ("V", "non_fighting"), ("H", "stoppage"))
    assert rotulo_de_fase("non_fighting") == "non-fighting"
    assert len(estados_activos()) == 3

    box = catalogo.paquete("box").tiempo_movimiento()
    assert box["phases"] == ["fighting", "non_fighting", "stoppage"] and box["letters"] == ["C", "V", "H"]
    assert box["default_analysis"] == "complete"
    catalogo.establecer("box")
    assert teclas_de_fase() == {"1": "fighting", "2": "non_fighting", "3": "stoppage"}

    kb = catalogo.paquete("kickboxing").tiempo_movimiento()
    assert kb["phases"] == ["fighting", "non_fighting", "stoppage"] and kb["letters"] == ["C", "V", "H"]
    assert kb["default_analysis"] == "complete"
    assert [v for _t, v in kb["analyses"]] == ["technical_tactical", "time_motion", "complete"]
    catalogo.establecer("kickboxing")
    assert teclas_de_fase() == {"1": "fighting", "2": "non_fighting", "3": "stoppage"}
    assert letras_de_fase() == (("C", "fighting"), ("V", "non_fighting"), ("H", "stoppage"))
    assert [rotulo_de_fase(e) for e in estados_activos()] == [
        "high-intensity activity", "low-intensity activity", "referee pause"]
    from karlos_core.tiempo_movimiento import nota_del_metodo
    nota = nota_del_metodo("")
    assert "Ouergui et al." in nota and "10.1519/JSC.0000000000000579" in nota


def test_el_excel_del_taekwondo_lleva_la_hoja_y_el_del_karate_no(tmp_path):
    from openpyxl import load_workbook
    catalogo.establecer("taekwondo")
    em = catalogo.paquete("taekwondo").salidas().exportador()
    em.set_bout_info({"athlete_a_name": "Uno", "athlete_b_name": "Dos"})
    em.set_sport_id("taekwondo")
    em.set_fps(FPS)
    em.set_records(_acciones())
    em.set_tiempo_movimiento(ASALTOS, FASES, 2.0)
    ruta = em.export_xlsx(tmp_path / "tkd.xlsx")
    from karlos_core.tests.apoyo_libro import celdas
    datos = celdas(ruta)
    crudos = [(f["athlete"], f["round"], f["interval_n"], f["state"], f["start_frame"], f["end_frame"])
              for f in datos["tm_intervals"]]
    assert crudos[:2] == [("Chung", 1, 1, "non-fighting", 0, 299), ("Chung", 1, 2, "fighting", 300, 599)]
    primero_del_2 = next(f for f in crudos if f[1] == 2)
    assert primero_del_2[2] == 1 and primero_del_2[4] == 4000
    rondas = datos["tm_rounds"]
    totales = [(f["athlete"], f["round"], f["marked_intervals_total_s"]) for f in rondas
               if f.get("marked_intervals_total_s") is not None]
    assert totales == [("Chung", 1, 120.0), ("Chung", 2, 120.0)]
    assert all((f["scope"] == "bout") == (f["round"] is None) for f in rondas)
    fuentes = {(f["athlete"], f["round"] if f["scope"] == "round" else "All", f["source"]) for f in rondas}
    assert fuentes == {("Chung", 1, "marked"), ("Chung", 1, "derived"), ("Chung", 2, "marked"),
                       ("Chung", 2, "derived"), ("Chung", "All", "marked"), ("Chung", "All", "derived"),
                       ("Hong", 1, "derived"), ("Hong", 2, "derived"), ("Hong", "All", "derived")}

    def estado(atleta, asalto, fuente, clave):
        return next(f["time_s"] for f in datos["tm_states"] if (f["athlete"], f["round"], f["source"], f["state_key"])
                    == (atleta, asalto, fuente, clave))

    def ronda(atleta, asalto, fuente):
        return next(f for f in rondas if (f["athlete"], f["round"], f["source"]) == (atleta, asalto, fuente))
    assert estado("Chung", 2, "marked", "non_fighting") == 120.0 and estado("Chung", 2, "marked", "fighting") == 0.0
    assert ronda("Chung", 1, "marked")["round_s"] == 120.0
    assert estado("Chung", 1, "marked", "fighting") == 10.0
    assert estado("Chung", 1, "marked", "stoppage") == 10.0
    assert ronda("Chung", 1, "derived")["fighting_periods"] == 1
    assert estado("Chung", 1, "derived", "stoppage") == round(10.0 + 1 / FPS, 2)
    assert ronda("Hong", 1, "derived")["fighting_periods"] == 1
    texto = " ".join(str(v) for h in ("tm_rounds", "tm_states", "tm_intervals") for f in datos[h] for v in f.values() if v)
    assert "Chung" in texto and "Hong" in texto and "AKA" not in texto

    em.sin_tiempo_movimiento()
    sin = celdas(em.export_xlsx(tmp_path / "sin.xlsx"))
    assert not sin["tm_rounds"] and not sin["tm_states"] and not sin["tm_intervals"]


def test_la_ventana_de_datos_ya_no_pregunta_que_se_analiza():
    from karlos_core.views.bout_info_popup import BoutInfoPopup
    catalogo.establecer("karate")
    assert "analysis" not in BoutInfoPopup("AKA", "AO", sport_id="karate")._combos


def test_la_sesion_guarda_las_fases_con_los_asaltos(tmp_path):
    from pathlib import Path
    from karlos_core.controllers.session_manager import SessionManager
    sm = SessionManager()
    (tmp_path / "v.mp4").write_bytes(b"")
    ruta = sm.save_session(video_path=str(tmp_path / "v.mp4"), bout_info={}, fight_start=0,
                           fight_end=100, records=[], asaltos=ASALTOS, fases=FASES)
    datos = SessionManager._load_from_path(Path(ruta))
    assert datos["fases"] == FASES and datos["asaltos"] == ASALTOS


def test_el_dialogo_de_analisis_recuerda_la_eleccion():
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QKeyEvent
    from karlos_core.views import dialogo_analisis as da
    catalogo.establecer("karate")
    cfg, _meta = load_config("karate")
    assert da.analisis_por_defecto() == "complete"
    d = da.DialogoAnalisis(cfg.colors)
    assert len(d._tarjetas) == 3 and d._tarjetas["complete"].elegida
    d._elegir("time_motion")
    assert d.analisis == "time_motion" and da.analisis_por_defecto() == "time_motion"
    otro = da.DialogoAnalisis(cfg.colors)
    assert otro.analisis == "time_motion"
    otro.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key_3, Qt.NoModifier))
    assert otro.analisis == "complete" and da.analisis_por_defecto() == "complete"


def test_el_orden_de_las_tarjetas_es_del_mas_acotado_al_mas_completo():
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QKeyEvent
    from karlos_core.views import dialogo_analisis as da
    catalogo.establecer("karate")
    cfg, _meta = load_config("karate")
    d = da.DialogoAnalisis(cfg.colors)
    assert list(d._tarjetas) == ["time_motion", "technical_tactical", "complete"]
    for tecla, esperado in ((Qt.Key_1, "time_motion"),
                            (Qt.Key_2, "technical_tactical"),
                            (Qt.Key_3, "complete")):
        d.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, tecla, Qt.NoModifier))
        assert d.analisis == esperado


def test_sin_duraciones_no_se_deriva_nada():
    from karlos_core.models.fases import por_asaltos
    con = por_asaltos(ASALTOS, _acciones(), None, FPS, 2.0)
    sin = por_asaltos(ASALTOS, _acciones(), None, FPS, 2.0, derivar=False)
    assert con[0]["derivadas"] is not None and sin[0]["derivadas"] is None


def test_los_periodos_de_lucha_no_se_rotulan_como_ataques():
    from openpyxl import Workbook
    from karlos_core.tests.apoyo_libro import hoja_tiempo as hoja_excel
    wb = Workbook()
    hoja_excel(wb.active, _acciones(), ASALTOS, FASES, FPS, 2.0)
    filas = [list(f) for f in wb.active.iter_rows(values_only=True)]
    cabecera = next(f for f in filas if f[0] == "Athlete" and "Source" in f)
    assert "Fighting periods" in cabecera and "Mean fighting period s" in cabecera
    marcada = next(f for f in filas if f[:3] == ["AKA", 1, "marked"])
    assert marcada[cabecera.index("Fighting periods")] == 1
    assert marcada[cabecera.index("Mean fighting period s")] == 10.0
    for rotulo in ("Attacks", "Mean attack s"):
        assert not any(rotulo in f for f in filas)


def test_el_dialogo_tiene_atras():
    from karlos_core.views import dialogo_analisis as da
    catalogo.establecer("karate")
    cfg, _meta = load_config("karate")
    d = da.DialogoAnalisis(cfg.colors)
    cerrado = []
    d.rejected.connect(lambda: cerrado.append(1))
    d._volver.click()
    assert cerrado == [1]


