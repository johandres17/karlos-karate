from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from karlos_core import catalogo
from karlos_core.models.annotation import Annotation

FPS = 30000 / 1001
FOTOGRAMAS = 1200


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


def _anotador(deporte, analisis, video, tmp_path, monkeypatch):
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
    catalogo.establecer(deporte)
    copia = tmp_path / video.name
    shutil.copy(video, copia)
    identidad.ajustes().setValue(ANALISIS, analisis)
    cfg, meta = load_config(deporte)
    ctl = AnnotationController(cfg, meta)
    ctl.aplicar_modo_inicial()
    ctl.show()
    ctl._poner_analisis_activo(analisis)
    ctl.sessions = [FightSession(id=1, video_path=str(copia), video_name=copia.name,
                                 status="Pending", fps=FPS)]
    ctl._on_session_selected(0)
    if not ctl._en_modo_pro():
        ctl._entrar_modo_asistido()
    ctl.video_manager.fight_start = 10
    ctl.video_manager.fight_end = FOTOGRAMAS - 10
    ctl.window.annotation_panel.set_athlete("AKA")
    QApplication.processEvents()
    assert ctl._analisis_del_combate() == analisis
    return ctl


@pytest.fixture()
def tkd(video, tmp_path, monkeypatch):
    return _anotador("taekwondo", "complete", video, tmp_path, monkeypatch)


@pytest.fixture()
def box(video, tmp_path, monkeypatch):
    return _anotador("box", "complete", video, tmp_path, monkeypatch)


def _anotar(c, atleta, inicio, fin, claves):
    c.window.annotation_panel.set_athlete(atleta)
    c.video_manager.goto(inicio)
    c._marcar_inicio()
    for clave in claves:
        c._guia_elegir(clave)
    if c.state_machine.can_select_technique():
        c.video_manager.goto(fin)
        c._marcar_fin()
    QApplication.processEvents()


def _filas(c):
    return list(c.window.table_view.records)


def _csv_y_vuelta(c, ruta):
    from karlos_core.tests import apoyo_libro as libro_combate
    vm = c.video_manager
    libro_combate.escribir(ruta, _filas(c), bout_info=dict(c._bout_info), video=c._video_path,
                         fps=vm.fps, fight_start=vm.fight_start, fight_end=vm.fight_end)
    return libro_combate.leer(ruta)


def test_el_acto_del_gam_jeom_en_una_parada_se_guarda(tkd, tmp_path):
    _anotar(tkd, "AKA", 200, 260, ["parada", "P:Gam-jeom", "A:Grabbing or Pushing"])
    parada = next(f for f in _filas(tkd) if f.athlete == "AKA")
    assert parada.technique == "Referee Stop - Gam-jeom"
    assert parada.sport_specific_data["sanction"] == "Grabbing or Pushing"
    assert parada.level == ""
    _, leidas = _csv_y_vuelta(tkd, tmp_path / "c.xlsx")
    vuelta = next(f for f in leidas if f.athlete == "AKA")
    assert vuelta.sport_specific_data["sanction"] == "Grabbing or Pushing"


def test_el_gam_jeom_de_una_parada_se_cuenta_una_vez(tkd, tmp_path):
    from karlos_core.informe_tecnico import resumen
    _anotar(tkd, "AKA", 200, 260, ["parada", "P:Gam-jeom", "A:Grabbing or Pushing"])
    r = resumen(_filas(tkd), True, catalogo.activo().reglamento.puntos)["atletas"]
    assert (r["AKA"]["sanciones"], r["AO"]["sanciones"]) == (1, 0)
    assert not r["AKA"]["por_acto"]
    assert r["AO"]["puntos_de_sancion"] == 1
    from karlos_core.tests import apoyo_libro as libro_combate
    filas = libro_combate.componer(_filas(tkd), fps=FPS, fight_start=10, fight_end=FOTOGRAMAS - 10)["events"]
    assert [(f["sanctions_a"], f["sanctions_b"]) for f in filas] == [(0, 0), (1, 0)]
    _anotar(tkd, "AKA", 400, 440, ["D:Dodge"])
    ultima = libro_combate.componer(_filas(tkd), fps=FPS, fight_start=10, fight_end=FOTOGRAMAS - 10)["events"][-1]
    assert (ultima["sanctions_a"], ultima["sanctions_b"]) == (1, 0)


def test_un_gam_jeom_dentro_de_la_parada_del_otro_guarda_sus_frames(tkd):
    _anotar(tkd, "AKA", 300, 380, ["parada", "P:Kal-yeo"])
    antes = _filas(tkd)[0]
    copia = (antes.athlete, antes.technique, antes.f_start, antes.f_end, dict(antes.sport_specific_data))
    _anotar(tkd, "AO", 330, 420, ["parada", "P:Gam-jeom", "A:Grabbing or Pushing"])
    filas = _filas(tkd)
    aka = [f for f in filas if f.athlete == "AKA"]
    ao = [f for f in filas if f.athlete == "AO"]
    assert (antes.athlete, antes.technique, antes.f_start, antes.f_end,
            dict(antes.sport_specific_data)) == copia
    assert len(ao) == 1 and len(aka) == 2
    assert (ao[0].technique, ao[0].f_start, ao[0].f_end) == ("Referee Stop - Gam-jeom", 330, 420)
    assert ao[0].sport_specific_data["sanction"] == "Grabbing or Pushing"
    punto = next(f for f in aka if f is not antes)
    assert (punto.subcategory, punto.score, punto.f_start, punto.f_end) == ("Gam-jeom", "1_PT", 330, 420)
    assert tkd.state_machine.can_mark_start()


def test_otra_parada_propia_dentro_de_la_suya_es_una_fila_mas(tkd):
    _anotar(tkd, "AKA", 300, 380, ["parada", "P:Gam-jeom", "A:Grabbing or Pushing"])
    antes = [(f.athlete, f.technique, f.f_start, f.f_end) for f in _filas(tkd)]
    assert len(antes) == 2
    _anotar(tkd, "AKA", 340, 420, ["parada", "P:Kal-yeo"])
    despues = [(f.athlete, f.technique, f.f_start, f.f_end) for f in _filas(tkd)]
    assert sorted(despues) == sorted(antes + [("AKA", "Referee Stop - Kal-yeo", 340, 420)])
    tkd.undo_stack.undo()
    assert sorted([(f.athlete, f.technique, f.f_start, f.f_end) for f in _filas(tkd)]) == sorted(antes)


def test_el_punto_automatico_y_la_parada_del_otro_son_filas_aparte(tkd):
    _anotar(tkd, "AKA", 300, 380, ["parada", "P:Gam-jeom", "A:Grabbing or Pushing"])
    _anotar(tkd, "AO", 340, 420, ["parada", "P:Kal-yeo"])
    ao = [f for f in _filas(tkd) if f.athlete == "AO" and f.subcategory != "Gam-jeom"]
    assert [(f.technique, f.f_start, f.f_end) for f in ao] == [("Referee Stop - Kal-yeo", 340, 420)]
    assert any(f.subcategory == "Gam-jeom" for f in _filas(tkd) if f.athlete == "AO")


def test_un_aviso_dentro_de_la_parada_del_otro_cuenta_como_aviso(box):
    _anotar(box, "AKA", 300, 380, ["otra", "parada", "P:Break"])
    _anotar(box, "AO", 320, 360, ["otra", "parada", "P:Warning"])
    aka = [f for f in _filas(box) if f.athlete == "AKA"]
    ao = [f for f in _filas(box) if f.athlete == "AO"]
    assert [f.technique for f in aka] == ["Referee Stop - Break"]
    assert [(f.technique, f.f_start, f.f_end) for f in ao] == [("Referee Stop - Warning", 320, 360)]
    assert "ring_zone" not in ao[0].sport_specific_data
    paquete = catalogo.paquete("box")
    assert paquete.es_sancion(ao[0]) and not paquete.es_sancion(aka[0])


def test_las_anotaciones_nuevas_de_boxeo_no_exportan_zona_del_ring(box, tmp_path):
    from openpyxl import load_workbook
    _anotar(box, "AKA", 300, 330, ["K:Feint", "M:Upper Limb"])
    _anotar(box, "AO", 500, 520, ["otra", "parada", "P:Break"])
    _, leidas = _csv_y_vuelta(box, tmp_path / "b.xlsx")
    assert all("ring_zone" not in f.sport_specific_data for f in leidas)
    from karlos_core.tests.apoyo_libro import texto
    assert "ring_zone" not in texto(tmp_path / "b.xlsx")
    em = catalogo.activo().salidas().exportador()
    em.set_records(_filas(box))
    em.set_sport_id("box")
    em.set_fight_info(10, FOTOGRAMAS - 10, (FOTOGRAMAS - 20) / FPS)
    em.export_xlsx(tmp_path / "b2.xlsx", force=True)
    hoja = list(load_workbook(tmp_path / "b2.xlsx")["events"].iter_rows(values_only=True))
    assert "ring_zone" not in hoja[0]


@pytest.fixture()
def kb(video, tmp_path, monkeypatch):
    return _anotador("kickboxing", "complete", video, tmp_path, monkeypatch)


def test_un_aviso_oficial_dentro_del_break_del_otro_guarda_sus_frames(kb):
    _anotar(kb, "AKA", 300, 380, ["parada", "P:Break"])
    _anotar(kb, "AO", 320, 360, ["parada", "P:Official Warning"])
    aka = [f for f in _filas(kb) if f.athlete == "AKA"]
    ao = [f for f in _filas(kb) if f.athlete == "AO"]
    assert [f.technique for f in aka] == ["Referee Stop - Break"]
    assert [(f.technique, f.f_start, f.f_end) for f in ao] == [
        ("Referee Stop - Official Warning", 320, 360)]
    paquete = catalogo.paquete("kickboxing")
    assert paquete.es_sancion(ao[0]) and not paquete.es_sancion(aka[0])


@pytest.fixture()
def kar(video, tmp_path, monkeypatch):
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: avisos.append(a)))
    c = _anotador("karate", "complete", video, tmp_path, monkeypatch)
    c.avisos_de_prueba = avisos
    return c


PARADA_KARATE = ["parada", "Referee"]
GOLPE_KARATE = ["ataque", "Tsuki|Rear", "|Chudan", "Act:Direct", "Res:NoScore"]


def _marcas(c):
    return sorted((f.athlete, f.category, int(f.f_start), int(f.f_end)) for f in _filas(c))


def test_una_parada_que_acaba_dentro_de_la_del_otro_guarda_sus_frames_y_no_pierde_la_siguiente(kar):
    _anotar(kar, "AKA", 300, 400, PARADA_KARATE)
    _anotar(kar, "AO", 250, 350, PARADA_KARATE)
    _anotar(kar, "AO", 600, 615, GOLPE_KARATE)
    assert _marcas(kar) == [("AKA", "REFEREE STOP", 300, 400), ("AO", "ATTACK", 600, 615),
                            ("AO", "REFEREE STOP", 250, 350)]
    assert not kar.avisos_de_prueba


def test_se_solapan_cuantas_filas_marque_el_observador(kar):
    marcas = [("AKA", 300, 400, PARADA_KARATE), ("AKA", 350, 450, PARADA_KARATE),
              ("AKA", 360, 370, GOLPE_KARATE), ("AO", 320, 380, PARADA_KARATE),
              ("AO", 200, 500, PARADA_KARATE), ("AO", 365, 375, GOLPE_KARATE),
              ("AO", 366, 376, GOLPE_KARATE)]
    for atleta, inicio, fin, claves in marcas:
        _anotar(kar, atleta, inicio, fin, claves)
    esperado = sorted((a, "ATTACK" if c is GOLPE_KARATE else "REFEREE STOP", i, f) for a, i, f, c in marcas)
    assert _marcas(kar) == esperado
    assert {f.technique for f in _filas(kar) if f.category == "REFEREE STOP"} == {"Referee"}
    assert not kar.avisos_de_prueba


@pytest.mark.parametrize("abandono", ["cancelar", "descartar", "falta"])
def test_un_fin_marcado_y_abandonado_no_pasa_a_la_accion_siguiente(kar, abandono):
    kar.video_manager.goto(300)
    kar._marcar_inicio()
    kar.video_manager.goto(310)
    kar._marcar_fin()
    if abandono == "cancelar":
        kar._guia_atras()
    elif abandono == "descartar":
        kar._guia_elegir("descartar")
    else:
        kar._guia_elegir("falta")
        kar._guia_elegir(kar._arbol.paso_actual().opciones[0][1])
    _anotar(kar, "AKA", 500, 515, GOLPE_KARATE)
    assert ("AKA", "ATTACK", 500, 515) in _marcas(kar)
    assert not kar.avisos_de_prueba


def test_la_zona_de_la_pierna_y_el_miembro_van_y_vuelven(kb, tmp_path):
    from openpyxl import load_workbook
    _anotar(kb, "AKA", 300, 330, ["patada", "K:Low Kick", "L:Lead", "LZ:Calf", "T:Attack",
                                  "R:SCORED"])
    _anotar(kb, "AO", 500, 520, ["K:Feint", "M:Foot"])
    _, leidas = _csv_y_vuelta(kb, tmp_path / "k.xlsx")
    assert [f.sport_specific_data.get("q:Leg Zone") for f in leidas] == ["Calf", None]
    assert [(f.technique, f.level, f.score) for f in leidas] == [
        ("Low Kick", "Legs", "SCORED"), ("Feint", "Foot", "NONE")]
    assert leidas[0].sport_specific_data["stance"] == "Lead"
    em = catalogo.activo().salidas().exportador()
    em.set_records(_filas(kb))
    em.set_sport_id("kickboxing")
    em.set_fight_info(10, FOTOGRAMAS - 10, (FOTOGRAMAS - 20) / FPS)
    em.export_xlsx(tmp_path / "k2.xlsx", force=True)
    from karlos_core.tests.apoyo_libro import celdas
    datos = celdas(tmp_path / "k2.xlsx")
    (columna,) = [f["column"] for f in datos["dictionary"] if f["source"] == "q:Leg Zone"]
    assert columna == "q_leg_zone"
    assert [f[columna] for f in datos["events"]] == ["Calf", None]


def test_sin_zona_del_ring_no_hay_columna(tkd, tmp_path):
    from openpyxl import load_workbook
    _anotar(tkd, "AKA", 300, 330, ["D:Dodge"])
    _csv_y_vuelta(tkd, tmp_path / "t.xlsx")
    cabecera = [c.value for c in load_workbook(tmp_path / "t.xlsx")["events"][1]]
    assert "ring_zone" not in cabecera
    em = catalogo.activo().salidas().exportador()
    em.set_records(_filas(tkd))
    em.set_sport_id("taekwondo")
    em.export_xlsx(tmp_path / "t2.xlsx", force=True)
    hoja = list(load_workbook(tmp_path / "t2.xlsx")["events"].iter_rows(values_only=True))
    assert "ring_zone" not in hoja[0]


def test_en_el_tecnico_tactico_las_paradas_son_eventos_y_el_excel_se_escribe(video, tmp_path, monkeypatch):
    from openpyxl import load_workbook

    from karlos_core.models.state import FightSession
    c = _anotador("taekwondo", "technical_tactical", video, tmp_path, monkeypatch)
    assert c._modo_eventos()
    _anotar(c, "AKA", 300, 300, ["parada", "P:Kal-yeo"])
    _anotar(c, "AO", 500, 500, ["parada", "P:Gam-jeom", "A:Grabbing or Pushing"])
    _anotar(c, "AKA", 700, 700, ["D:Dodge"])
    paradas = [f for f in _filas(c) if f.category == "REFEREE STOP"]
    assert len(paradas) == 3 and all(f.duration_s is None for f in paradas)
    vm = c.video_manager
    sesion = FightSession(id=1, video_path=c._video_path, status="In Progress",
                          bout_metadata=dict(c._bout_info), annotations=_filas(c), fps=vm.fps)
    destino = tmp_path / "tt.xlsx"
    assert c._export_session(sesion, destino, fight_start=vm.fight_start, fight_end=vm.fight_end,
                             fight_duration=(vm.fight_end - vm.fight_start) / vm.fps)
    from karlos_core.tests.apoyo_libro import celdas
    filas = celdas(destino)["events"]
    assert len(filas) == 4
    for fila in filas:
        assert fila["active_time_s"] is None
        assert fila["period"] == (f"Round_{fila['round']}" if fila["round"] else None)
        if fila["category"] == "REFEREE STOP":
            assert fila["duration_s"] is None


class TestAsaltosEnElCsv:
    def _filas(self):
        return [
            Annotation(athlete="AKA", category="ATTACK", subcategory="X", technique="A",
                       f_start=100, f_end=110, round=1),
            Annotation(athlete="AO", category="ATTACK", subcategory="X", technique="B",
                       f_start=200, f_end=210, round=0),
            Annotation(athlete="AKA", category="ATTACK", subcategory="X", technique="C",
                       f_start=300, f_end=310, round=3),
        ]

    @pytest.mark.parametrize("analisis", ["complete", "time_motion", "technical_tactical"])
    def test_el_asalto_de_cada_fila_vuelve(self, tmp_path, analisis):
        from karlos_core.tests import apoyo_libro as libro_combate
        catalogo.establecer("taekwondo")
        ruta = tmp_path / "r.xlsx"
        libro_combate.escribir(ruta, self._filas(), bout_info={"analysis": analisis}, fps=30.0)
        from karlos_core.tests.apoyo_libro import celdas
        assert [f["period"] for f in celdas(ruta)["events"]] == ["Round_1", "Outside_rounds", "Round_3"]
        _, leidas = libro_combate.leer(ruta)
        assert [f.round for f in leidas] == [1, 0, 3]

    def test_sin_asaltos_marcados_no_hay_linea_ni_asaltos(self, tmp_path):
        from karlos_core.tests import apoyo_libro as libro_combate
        catalogo.establecer("taekwondo")
        filas = self._filas()
        for f in filas:
            f.round = 0
        ruta = tmp_path / "r.xlsx"
        libro_combate.escribir(ruta, filas, fps=30.0)
        from karlos_core.tests.apoyo_libro import celdas
        assert not any(f["period"] == "Outside_rounds" or f["round"] for f in celdas(ruta)["events"])
        _, leidas = libro_combate.leer(ruta)
        assert [f.round for f in leidas] == [0, 0, 0]

    def test_el_karate_no_lleva_la_linea(self, tmp_path):
        from karlos_core.tests import apoyo_libro as libro_combate
        catalogo.establecer("karate")
        filas = self._filas()
        for f in filas:
            f.round = 1
        ruta = tmp_path / "k.xlsx"
        libro_combate.escribir(ruta, filas, fps=30.0)
        from karlos_core.tests.apoyo_libro import celdas
        assert not any(str(f["period"]).startswith(("Round_", "Outside")) for f in celdas(ruta)["events"])
        _, leidas = libro_combate.leer(ruta)
        assert [f.round for f in leidas] == [1, 1, 1]
