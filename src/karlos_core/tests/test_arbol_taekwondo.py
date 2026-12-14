from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from karlos_core import catalogo
from karlos_taekwondo.guided_tree import ArbolTaekwondo
from karlos_taekwondo.taekwondo_config import SPORT_CONFIG

CRITERIO = ["Direct Attack", "Indirect Attack", "Melee", "Correction",
            "Anticipatory Counterattack", "Simultaneous Counterattack",
            "Subsequent Counterattack", "Dodge", "Block", "Cut"]


@pytest.fixture(autouse=True)
def taekwondo():
    catalogo.establecer("taekwondo")
    yield


def recorrer(*claves) -> ArbolTaekwondo:
    a = ArbolTaekwondo()
    for c in claves:
        a.elegir(c)
    return a


def todos_los_caminos():
    pend, salida = [(ArbolTaekwondo(), 0)], []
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


class TestLoTacticoVaPrimero:
    def test_la_primera_pregunta_es_la_tactica(self):
        paso = ArbolTaekwondo().paso_actual()
        assert [c for _e, c in paso.opciones][:2] == ["T:Direct Attack", "T:Indirect Attack"]
        assert [t for _, t in paso.grupos][:2]

    def test_se_lee_traducido_y_se_guarda_en_ingles(self):
        etiquetas = dict((c, e) for e, c in ArbolTaekwondo().paso_actual().opciones)
        assert etiquetas["T:Direct Attack"] == "Ataque direto"
        assert etiquetas["D:Dodge"] == "Esquiva"
        tecnicas = recorrer("T:Direct Attack", "F:CIRCULAR KICKS").paso_actual().opciones
        assert ("Bandal-chagi", "K:Bandal-chagi") in tecnicas
        paradas = recorrer("parada").paso_actual().opciones
        assert paradas[0][1] == "P:Kal-yeo" and ("Kye-shi", "P:Kye-shi") in paradas

    def test_los_diez_valores_del_criterio_se_pueden_anotar(self):
        tacticas = {a.tactica for a, _ in todos_los_caminos() if a.tactica}
        assert tacticas == set(CRITERIO)

    def test_una_respuesta_no_excluye_a_la_otra(self):
        patada = recorrer("T:Direct Attack", "F:CIRCULAR KICKS", "K:Bandal-chagi",
                          "L:Rear Leg", "S:Right", "Z:Head", "R:Score")
        assert patada.completa
        assert patada.resultado()[1] == (
            "Action: Direct Attack | Stance: Rear Leg | Sidedness: Right | "
            "Target: Head | Contact: Score")
        bloqueo = recorrer("bloqueo", "K:Leg Block", "L:Front Leg", "S:Left", "R:NoScore")
        assert bloqueo.completa
        assert bloqueo.resultado()[1] == (
            "Action: Block | Stance: Front Leg | Sidedness: Left | Contact: NoScore")

    def test_la_lista_tactica_es_la_misma_que_la_del_modo_manual(self):
        patada = next(t for g in SPORT_CONFIG["taxonomy"]
                      for t in g["techniques"] if t["name"] == "Dollyeo-chagi")
        del_arbol = {a.tactica for a, _ in todos_los_caminos()
                     if a.tecnica == "Dollyeo-chagi"}
        assert del_arbol == set(patada["levels_config"]["Action"])


class TestCoste:
    def test_lo_frecuente_esta_en_la_primera_pantalla(self):
        paso = ArbolTaekwondo().paso_actual()
        assert len(paso.opciones) == 10
        claves = [c for _e, c in paso.opciones]
        for imprescindible in ("K:Feint", "D:Dodge", "D:Cut"):
            assert imprescindible in claves

    def test_una_esquiva_cuesta_una_pregunta(self):
        a = recorrer("D:Dodge")
        assert a.completa and a.resultado()[0] == "Dodge"

    def test_una_finta_cuesta_dos(self):
        a = recorrer("K:Feint", "M:Upper Limb")
        assert a.completa and a.tactica is None
        assert a.resultado()[1] == "Limb: Upper Limb"

    def test_una_patada_entera_cuesta_siete(self):
        assert recorrer("T:Direct Attack", "F:CIRCULAR KICKS", "K:Bandal-chagi",
                        "L:Rear Leg", "S:Right", "Z:Head", "R:Score").completa

    def test_ninguna_accion_pasa_de_nueve_preguntas(self):
        assert max(n for _, n in todos_los_caminos()) <= 9

    def test_ninguna_pregunta_pasa_de_diez_opciones(self):
        vistas = set()
        pend = [ArbolTaekwondo()]
        while pend:
            a = pend.pop()
            paso = a.paso_actual()
            if paso is None:
                continue
            assert len(paso.opciones) <= 10
            for _, clave in paso.opciones:
                b = a.copiar()
                b.elegir(clave)
                if tuple(b._ruta) not in vistas:
                    vistas.add(tuple(b._ruta))
                    pend.append(b)


class TestCobertura:
    def test_toda_tecnica_del_deporte_se_puede_anotar(self):
        anotables = {a.tecnica for a, _ in todos_los_caminos() if a.tecnica}
        actos = {t["name"] for g in SPORT_CONFIG["taxonomy"]
                 if g["name"] == "PROHIBITED ACTS" for t in g["techniques"]}
        todas = {t["name"] for g in SPORT_CONFIG["taxonomy"] for t in g["techniques"]}
        assert todas - anotables - actos == {"Referee Stop"}
        assert "No Technique" in anotables

    def test_las_siete_paradas_del_reglamento(self):
        tipos = {a.tipo_de_parada for a, _ in todos_los_caminos() if a.tipo_de_parada}
        assert tipos == {p["name"] for p in SPORT_CONFIG["referee_stop_types"]}

    def test_el_gam_jeom_pregunta_por_que(self):
        a = recorrer("parada", "P:Gam-jeom")
        assert not a.completa
        assert a.paso_actual().opciones[0][1].startswith("A:")
        a.elegir("A:Grabbing or Pushing")
        assert a.completa and a.resultado()[1] == "Sanction: Grabbing or Pushing"
        assert recorrer("parada", "P:Kal-yeo").completa

    def test_el_ataque_sancionado_lleva_su_acto(self):
        a = recorrer("T:Direct Attack", "F:PUNCHES", "S:Right", "R:Foul",
                     "A:Hitting the Head with the Hand")
        assert a.completa and a.falta and not a.puntuo
        assert "Sanction: Hitting the Head with the Hand" in a.resultado()[1]

    def test_no_identificable_con_su_motivo(self):
        a = recorrer("no_ident", "Mot:Occluded")
        assert a.completa and a.no_identificable
        assert a.resultado() == ("Unidentifiable", "Reason: Occluded",
                                 "UNIDENTIFIED", "UNIDENTIFIED")
        assert recorrer("no_ident", "Mot:Other").pide_motivo_escrito


class TestCoherencia:
    def test_la_cadena_se_entiende_entera(self):
        from karlos_core.utils.merge_utils import parse_combined_level
        for a, _ in todos_los_caminos():
            if not a.tecnica:
                continue
            leida = parse_combined_level(a.resultado()[1])
            assert "raw" not in leida

    def test_la_zona_es_la_que_pone_los_puntos(self):
        from karlos_core.utils.config_loader import load_config
        cfg, _ = load_config("taekwondo")
        for claves, esperado in (
                (["T:Direct Attack", "F:TURNING KICKS", "K:Dwi-chagi", "S:Right", "Z:Head", "R:Score"], "6_PTS"),
                (["T:Direct Attack", "F:TURNING KICKS", "K:Dwi-chagi", "S:Right", "Z:Trunk", "R:Score"], "4_PTS"),
                (["T:Direct Attack", "F:CIRCULAR KICKS", "K:Bandal-chagi", "L:Rear Leg", "S:Right", "Z:Head", "R:Score"], "3_PTS"),
                (["T:Direct Attack", "F:PUNCHES", "S:Right", "R:Score"], "1_PT")):
            a = recorrer(*claves)
            tecnica, _nivel, _cat, grupo = a.resultado()
            grupo_cfg = next(c for c in cfg.categories if c.name == grupo)
            assert a.puntuo
            assert cfg.scoring_engine.calculate_score(
                tecnica, a.nivel or "", grupo_cfg) == esperado

    def test_lo_que_no_puntua_no_da_puntos(self):
        a = recorrer("T:Direct Attack", "F:CIRCULAR KICKS", "K:Bandal-chagi", "L:Rear Leg",
                     "S:Right", "Z:Head", "R:NoScore")
        assert not a.puntuo

    def test_copiar_conserva_el_recorrido(self):
        a = recorrer("contra", "T:Simultaneous Counterattack", "F:TURNING KICKS", "K:Dwi-chagi")
        b = a.copiar()
        b.elegir("S:Left")
        assert a.lado is None and b.lado == "Left"
        assert a.respuestas() == b.respuestas()[:-1]

    def test_desde_cualquier_camino_se_deshace_hasta_el_principio(self):
        for a, n in todos_los_caminos():
            for _ in range(n):
                assert a.retroceder()
            assert a.paso_actual() is not None
            assert a.respuestas() == []

    def test_el_arbol_no_descarta_nada(self):
        assert not ArbolTaekwondo().descartada
        assert not recorrer("D:Dodge").es_falta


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
    cfg, meta = load_config("taekwondo")
    from karlos_core import identidad
    identidad.ajustes().setValue("inicio/analisis", "technical_tactical")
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


def test_el_taekwondo_trae_su_arbol():
    assert catalogo.asistido_disponible()
    assert isinstance(catalogo.paquete("taekwondo").arbol(), ArbolTaekwondo)


def test_la_anotacion_guiada_se_abre_al_entrar(c):
    assert c._en_modo_pro()


def test_una_patada_contestada_entera_llega_a_la_tabla(c):
    _anotar(c, 1000, 1030, ["contra", "T:Simultaneous Counterattack", "F:CIRCULAR KICKS",
                            "K:Bandal-chagi", "L:Rear Leg", "S:Right", "Z:Head", "R:Score"])
    fila = c.window.table_view.records[-1]
    assert (fila.technique, fila.level, fila.score) == ("Bandal-chagi", "Head", "3_PTS")
    assert fila.sport_specific_data["action_type"] == "Simultaneous Counterattack"
    assert fila.sport_specific_data["q:Sidedness"] == "Right"
    assert fila.sport_specific_data["stance"] == "Rear Leg"


def test_el_gam_jeom_del_arbol_da_su_punto_al_rival(c):
    _anotar(c, 2000, 2060, ["parada", "P:Gam-jeom", "A:Grabbing or Pushing"])
    filas = c.window.table_view.records
    parada = next(f for f in filas if f.athlete == "AKA" and f.category == "REFEREE STOP")
    punto = next(f for f in filas if f.athlete == "AO")
    assert "Gam-jeom" in parada.technique
    assert punto.score == "1_PT" and "point for opponent" in punto.technique
    paquete = catalogo.paquete("taekwondo")
    assert paquete.es_sancion(parada)
    assert not paquete.es_sancion(punto)


def test_el_kal_yeo_no_sanciona(c):
    _anotar(c, 3000, 3040, ["parada", "P:Kal-yeo"])
    parada = c.window.table_view.records[-1]
    assert "Kal-yeo" in parada.technique
    assert not catalogo.paquete("taekwondo").es_sancion(parada)


def _etiquetas(widget) -> str:
    from PySide6.QtWidgets import QLabel
    return " ".join(x.text() for x in widget.findChildren(QLabel))


def test_el_autodiagnostico_mira_el_deporte_de_la_edicion(monkeypatch, capsys):
    import karlos_core.main as m
    from karlos_core.utils.config_loader import load_config
    QApplication.instance() or QApplication([])
    catalogo.establecer("taekwondo")
    pedidos = []

    def espia(sport_id):
        pedidos.append(sport_id)
        return load_config(sport_id)

    monkeypatch.setattr("karlos_core.utils.config_loader.load_config", espia)
    monkeypatch.setattr(m, "_probar_video", lambda *a, **k: (True, ""), raising=False)
    try:
        m.diagnostico()
    except SystemExit:
        pass
    capsys.readouterr()
    assert "taekwondo" in pedidos
    assert "karate" not in pedidos


def _marcar(c, frame, tecla):
    c.video_manager.goto(frame)
    (c._on_fight_start_with_ui if tecla == "F" else c._on_fight_end_handler)()
    QApplication.processEvents()


def test_cada_asalto_tiene_su_inicio_y_su_fin(c, monkeypatch):
    from karlos_core.views.fight_end_popup import FightEndPopup
    fines = []
    monkeypatch.setattr(FightEndPopup, "exec", lambda self: fines.append(1))

    assert c._asaltos is not None and c._asaltos.total == 3
    _marcar(c, 1000, "F")
    _marcar(c, 4600, "G")
    assert (c._asaltos.inicio(1), c._asaltos.fin(1)) == (1000, 4600)
    assert c._asaltos.en_curso == 2
    assert not fines

    _marcar(c, 5200, "F")
    _marcar(c, 8000, "G")
    _marcar(c, 8600, "F")
    _marcar(c, 11000, "G")
    assert c._asaltos.marcados == 3
    assert fines
    assert (c.video_manager.fight_start, c.video_manager.fight_end) == (1000, 11000)


def test_cada_accion_lleva_el_asalto_en_que_cae(c):
    _marcar(c, 1000, "F"); _marcar(c, 4600, "G")
    _marcar(c, 5200, "F")
    _anotar(c, 7000, 7030, ["T:Direct Attack", "F:CIRCULAR KICKS", "K:Bandal-chagi",
                            "L:Rear Leg", "S:Right", "Z:Head", "R:Score"])
    assert c.window.table_view.records[-1].round == 2
    _anotar(c, 2000, 2030, ["D:Dodge"])
    assert c.window.table_view.records[-1].round == 1


def test_cambiar_de_atleta_no_borra_los_asaltos(c):
    _marcar(c, 1000, "F"); _marcar(c, 4600, "G")
    c.fight_controller.on_analyze_other_athlete()
    QApplication.processEvents()
    assert (c._asaltos.inicio(1), c._asaltos.fin(1)) == (1000, 4600)
    assert c.video_manager.fight_start == 1000


def test_los_asaltos_vuelven_al_reabrir_el_combate(c, tmp_path):
    _marcar(c, 1000, "F"); _marcar(c, 4600, "G"); _marcar(c, 5200, "F")
    c._save_session()
    datos = c.session_manager.load_session(c._video_path)
    assert [f["inicio"] for f in datos["asaltos"]] == [1000, 5200, None]
    c._asaltos = None
    c._nuevos_asaltos()
    c._reponer_asaltos(datos["asaltos"])
    assert (c._asaltos.inicio(1), c._asaltos.fin(1)) == (1000, 4600)
    assert c._asaltos.en_curso == 2


def test_cerrar_un_asalto_sin_abrirlo_avisa(c):
    mensajes = []
    c.window.set_status_message = lambda m: mensajes.append(m)
    _marcar(c, 4600, "G")
    assert any("início" in m for m in mensajes)
    assert c._asaltos.marcados == 0


def test_el_karate_sigue_con_su_inicio_y_su_fin(c):
    assert catalogo.paquete("karate").reglamento.asaltos == 1


class TestLoQueNoTienePorQueInventarse:
    def test_una_accion_puede_no_tener_lado(self):
        a = recorrer("T:Direct Attack", "F:CIRCULAR KICKS", "K:Bandal-chagi",
                     "L:Front Leg", "S:Neutral")
        assert a.lado == "Neutral"
        assert a.paso_actual().pregunta != _PREGUNTA_PIERNA()
        assert "Sidedness: Neutral" in a.resultado()[1]

    def test_una_accion_puede_no_llegar_a_ninguna_zona(self):
        a = recorrer("T:Direct Attack", "F:CIRCULAR KICKS", "K:Bandal-chagi",
                     "L:Rear Leg", "S:Right", "Z:No zone")
        assert a.completa and not a.puntuo
        assert "Target: No zone" in a.resultado()[1]
        assert "Contact: NoScore" in a.resultado()[1]

    def test_el_arbitro_para_porque_fallan_los_instrumentos(self):
        a = recorrer("parada", "P:Instruments Not Working")
        assert a.completa and a.tipo_de_parada == "Instruments Not Working"
        assert not catalogo.paquete("taekwondo").es_sancion(
            _fila_de_parada(a.tipo_de_parada))

    def test_el_arbol_sigue_terminando_siempre(self):
        assert max(n for _a, n in todos_los_caminos()) <= 9


def _PREGUNTA_PIERNA():
    from karlos_core.utils.i18n import I18n
    return I18n().t("tkd.q_pierna")


def _fila_de_parada(tipo):
    from karlos_core.models.annotation import Annotation
    return Annotation(athlete="AKA", category="REFEREE STOP", subcategory="REFEREE STOP",
                      technique=f"Referee Stop - {tipo}")


class TestLaEstructuraDelArbol:
    def test_despues_de_la_tactica_viene_la_familia_y_luego_la_tecnica(self):
        a = recorrer("T:Direct Attack")
        claves = [c for _e, c in a.paso_actual().opciones]
        assert claves == ["F:LINEAR KICKS", "F:CIRCULAR KICKS", "F:TURNING KICKS",
                          "F:PUNCHES", "F:NO TECHNIQUE"]
        a.elegir("F:LINEAR KICKS")
        assert [c[2:] for _e, c in a.paso_actual().opciones] == [
            "Ap-chagi", "Yeop-chagi", "Mireo-chagi", "Naeryeo-chagi", "Huryeo-chagi"]

    def test_la_familia_de_una_sola_tecnica_no_pregunta_cual(self):
        a = recorrer("T:Melee", "F:PUNCHES")
        assert a.tecnica == "Jireugi" and a.zona == "Trunk"
        assert a.paso_actual().opciones[0][1] == "S:Right"

    def test_una_accion_puede_no_tener_tecnica(self):
        a = recorrer("T:Indirect Attack", "F:NO TECHNIQUE")
        assert a.completa and a.resultado()[:3] == ("No Technique", "Action: Indirect Attack", "ATTACK")

    def test_la_pierna_y_el_lado_son_dos_bloques(self):
        a = recorrer("T:Direct Attack", "F:CIRCULAR KICKS", "K:Bandal-chagi")
        assert [c for _e, c in a.paso_actual().opciones] == ["L:Front Leg", "L:Rear Leg"]
        a.elegir("L:Rear Leg")
        assert [c for _e, c in a.paso_actual().opciones] == ["S:Right", "S:Left", "S:Neutral"]

    def test_como_acaba_ensena_el_valor_pero_solo_el_del_reglamento(self):
        cabeza = recorrer("T:Direct Attack", "F:TURNING KICKS", "K:Dwi-chagi", "S:Right", "Z:Head")
        assert [e for e, _c in cabeza.paso_actual().opciones][0] == "6 pontos"
        peto = recorrer("T:Direct Attack", "F:TURNING KICKS", "K:Dwi-chagi", "S:Right", "Z:Trunk")
        assert [e for e, _c in peto.paso_actual().opciones][0] == "4 pontos"
        puno = recorrer("T:Melee", "F:PUNCHES", "S:Left")
        assert [e for e, _c in puno.paso_actual().opciones][0] == "1 ponto"
        assert all(c in ("R:Score", "R:NoScore", "R:Foul")
                   for _e, c in puno.paso_actual().opciones)

    def test_el_kal_yeo_es_la_voz_y_lo_demas_el_motivo(self):
        a = recorrer("parada")
        opciones = a.paso_actual().opciones
        assert opciones[0][1] == "P:Kal-yeo"
        assert [c[2:] for _e, c in opciones[1:]] == [
            "Gam-jeom", "Gam-jeom (passivity, last 10 s)", "Knock Down", "Kye-shi",
            "IVR", "Instruments Not Working"]


class TestLaDefensaConLasMismasPreguntas:
    def test_el_corte_es_una_patada_y_puede_puntuar(self):
        a = recorrer("D:Cut", "F:LINEAR KICKS", "K:Yeop-chagi", "L:Front Leg",
                     "S:Right", "Z:Trunk")
        assert [e for e, _c in a.paso_actual().opciones][0] == "2 pontos"
        a.elegir("R:Score")
        assert a.completa and a.puntuo
        tecnica, cadena, categoria, grupo = a.resultado()
        assert (tecnica, categoria, grupo) == ("Yeop-chagi", "DEFENSE", "LINEAR KICKS")
        assert cadena == ("Action: Cut | Stance: Front Leg | Sidedness: Right | "
                          "Target: Trunk | Contact: Score")

    def test_el_corte_cuesta_lo_que_una_patada(self):
        a = recorrer("D:Cut", "F:CIRCULAR KICKS", "K:Bandal-chagi", "L:Rear Leg",
                     "S:Right", "Z:Head", "R:Score")
        assert a.completa and len(a.respuestas()) == 7

    def test_el_bloqueo_pregunta_como_acaba_porque_puede_ser_gam_jeom(self):
        a = recorrer("bloqueo", "K:Leg Block", "L:Front Leg", "S:Left")
        assert [c for _e, c in a.paso_actual().opciones] == ["R:NoScore", "R:Foul"]
        a.elegir("R:Foul")
        a.elegir("A:Kicking Below the Waist")
        assert a.completa and a.falta and not a.puntuo
        assert a.resultado()[1].endswith("Contact: Foul | Sanction: Kicking Below the Waist")
        assert len(recorrer("bloqueo", "K:Arm Block", "S:Right", "R:NoScore").respuestas()) == 4

    def test_la_esquiva_sigue_costando_una_tecla(self):
        a = recorrer("D:Dodge")
        assert a.completa and a.resultado()[1:3] == ("Action: Dodge", "DEFENSE")

    def test_la_patada_de_corte_ya_no_es_una_tecnica(self):
        assert "Cut Kick" not in {a.tecnica for a, _ in todos_los_caminos()}


def _abrir_asalto(c, frame=900):
    _marcar(c, frame, "F")


def _analisis(c, cual):
    c._poner_analisis_activo(cual)
    c._aplicar_analisis()
    QApplication.processEvents()


def test_en_el_tecnico_tactico_la_accion_es_un_evento_sin_fin(c):
    mensajes = []
    c.window.set_status_message = lambda m: mensajes.append(m)
    _analisis(c, "technical_tactical")
    assert c.window.annotation_panel.isVisible() and not c.window.panel_fases.isVisible()
    c.video_manager.goto(1000); c._marcar_fase("fighting")
    from karlos_core.utils.i18n import I18n
    assert c._fases.vacias and I18n().t("tm.sin_fases_tt") in mensajes
    antes = len(c.window.table_view.records)
    c.video_manager.goto(2000); c._marcar_inicio()
    for clave in ("T:Direct Attack", "F:CIRCULAR KICKS", "K:Bandal-chagi", "L:Rear Leg",
                  "S:Right", "Z:Head", "R:Score"):
        c._guia_elegir(clave)
    QApplication.processEvents()
    fila = c.window.table_view.records[-1]
    assert len(c.window.table_view.records) == antes + 1
    assert (fila.technique, fila.f_start, fila.f_end) == ("Bandal-chagi", 2000, 2000)
    assert fila.duration_s is None
    c.video_manager.goto(3000)
    assert c._guia_tecla("6")
    QApplication.processEvents()
    fila = c.window.table_view.records[-1]
    assert (fila.technique, fila.f_start, fila.f_end) == ("Dodge", 3000, 3000)
    assert fila.duration_s is None


def test_en_el_tiempo_movimiento_se_marcan_fases_y_no_acciones(c):
    mensajes = []
    c.window.set_status_message = lambda m: mensajes.append(m)
    _analisis(c, "time_motion")
    _abrir_asalto(c)
    assert c.window.panel_fases.isVisible()
    assert c.window.annotation_panel.isVisible()
    assert not c.window.annotation_panel._scroll_tecnicas.isVisible()
    assert c.shortcuts._on_fase is not None
    antes = len(c.window.table_view.records)
    c.video_manager.goto(1000); c._marcar_inicio()
    filas = c.window.table_view.records
    assert len(filas) == antes + 1 and filas[-1].category == "PHASE"
    assert (filas[-1].technique, filas[-1].athlete, filas[-1].f_start) == ("fighting", "AKA", 1000)
    assert c._fases.marcas == [(1000, "fighting")]
    c.video_manager.goto(1150); c._marcar_fin()
    filas = c.window.table_view.records
    assert (filas[-1].technique, filas[-1].f_start) == ("non_fighting", 1150)
    assert (filas[-2].f_end, round(filas[-2].duration_s, 2)) == (1149, round(149 / c.video_manager.fps, 2))
    assert c._guia_tecla("9")
    c.video_manager.goto(1300); c._guia_tecla("1")
    c.video_manager.goto(1600); c._guia_tecla("3")
    assert c._fases.marcas == [(1000, "fighting"), (1150, "non_fighting"), (1300, "fighting"),
                               (1600, "stoppage")]
    assert c.window.log_compacto.isVisible()
    c.video_manager.goto(1700); c._marcar_fase("stoppage")
    assert len(c._fases.marcas) == 4
    c.video_manager.goto(1200); c._marcar_fase("non_fighting")
    assert len(c._fases.marcas) == 4
    c._quitar_fase()
    assert c._fases.marcas == [(1000, "fighting"), (1150, "non_fighting"), (1300, "fighting")]
    assert c._abierta(c._filas_de_fase()[-1][1])
    c.undo_stack.undo()
    assert len(c._fases.marcas) == 4
    c.undo_stack.redo()
    assert len(c._fases.marcas) == 3
    c.video_manager.goto(1800); c._marcar_fase("stoppage")
    assert len(c._fases.marcas) == 4
    c.undo_stack.undo()
    assert len(c._fases.marcas) == 3 and c._abierta(c._filas_de_fase()[-1][1])
    assert c.window.video_panel.timeline._fases
    c._save_session()
    datos = c.session_manager.load_session(c._video_path)
    assert datos["fases"] == [{"fotograma": 1000, "fase": "fighting", "atleta": "AKA"},
                              {"fotograma": 1150, "fase": "non_fighting", "atleta": "AKA"},
                              {"fotograma": 1300, "fase": "fighting", "atleta": "AKA"}]
    c.window.annotation_panel.set_athlete("AO"); QApplication.processEvents()
    assert c._fases.vacias
    assert c._asaltos.marcados == 0 and c._asaltos.inicio(1) is None
    _abrir_asalto(c, 1050)
    c.video_manager.goto(1100); c._marcar_fase("non_fighting")
    c.video_manager.goto(1250); c._marcar_fase("fighting")
    assert c._fases.marcas == [(1100, "non_fighting"), (1250, "fighting")]
    assert {r.athlete for r in c.window.table_view.records if r.category == "PHASE"} == {"AKA", "AO"}
    c.window.annotation_panel.set_athlete("AKA"); QApplication.processEvents()
    assert c._fases.marcas == [(1000, "fighting"), (1150, "non_fighting"), (1300, "fighting")]
    assert c._fases_por_atleta["AO"].estado_en(1300) == "fighting"
    c.window.table_view.clear_all(); c._sincronizar_fases()
    c._reponer_fases([{"fotograma": 1000, "fase": "fighting"}, {"fotograma": 1300, "fase": "stoppage"}])
    assert c._fases_por_atleta[""].estado_en(1400) == "stoppage"
    assert c._fases.marcas == [(1000, "fighting"), (1300, "stoppage")]


def test_la_fase_se_lee_en_el_rotulo_del_asalto(c):
    _analisis(c, "time_motion")
    _marcar(c, 1000, "F")
    c.video_manager.goto(1200); c._marcar_fase("fighting")
    c.video_manager.goto(1250)
    QApplication.processEvents()
    assert "fighting" in c.window.video_panel._round_label.text()
    c.fight_controller.on_analyze_other_athlete()
    QApplication.processEvents()
    assert c._fases.marcas == [(1200, "fighting")]


def test_en_el_completo_hay_inicio_y_fin(c):
    _analisis(c, "complete")
    _abrir_asalto(c)
    assert c.window.annotation_panel.isVisible()
    assert not c._en_modo_fases()
    _anotar(c, 2000, 2030, ["D:Dodge"])
    fila = c.window.table_view.records[-1]
    assert (fila.technique, fila.f_start, fila.f_end) == ("Dodge", 2000, 2030)


def test_cerrar_el_ultimo_asalto_en_fases_ofrece_al_otro_atleta(c, monkeypatch):
    from karlos_core.views.fight_end_popup import FightEndPopup
    fines = []
    monkeypatch.setattr(FightEndPopup, "exec", lambda self: fines.append(self))
    _analisis(c, "time_motion")
    _marcar(c, 1000, "F")
    c.video_manager.goto(2000); c._marcar_fase("fighting")
    _marcar(c, 4600, "G")
    ultima = c._filas_de_fase()[-1][1]
    assert ultima.f_end == 4600 and not c._abierta(ultima)
    for ini, fin in ((5200, 8000), (8600, 11000)):
        _marcar(c, ini, "F"); _marcar(c, fin, "G")
    assert len(fines) == 1
    c._on_analyze_other_direct(); QApplication.processEvents()
    assert c.window.annotation_panel.athlete == "AO" and c._fases.vacias
    assert c._asaltos.marcados == 0


def test_el_libro_del_combate_lleva_las_fases_y_las_recupera(c, tmp_path):
    from karlos_core.models.state import FightSession
    from karlos_core.tiempo_movimiento import separar_fases
    _analisis(c, "time_motion")
    _marcar(c, 1000, "F"); _marcar(c, 4600, "G")
    c.video_manager.goto(1000); c._marcar_fase("non_fighting")
    c.video_manager.goto(1300); c._marcar_fase("fighting")
    c.video_manager.goto(1600); c._marcar_fase("stoppage")
    vm = c.video_manager
    sesion = FightSession(id=0, video_path=c._video_path, status="In Progress",
                          bout_metadata=dict(c._bout_info),
                          annotations=list(c.window.table_view.records), fps=vm.fps)
    ruta = tmp_path / "combate.xlsx"
    assert c._export_session(sesion, ruta, fight_start=1000, fight_end=4600, fight_duration=120.0)
    libro_combate = catalogo.activo().salidas().libro_del_combate()
    _cab, filas = libro_combate.leer(ruta)
    acciones, marcas = separar_fases(filas)
    assert not acciones
    assert marcas == [{"fotograma": 1000, "fase": "non_fighting", "atleta": "AKA"},
                      {"fotograma": 1300, "fase": "fighting", "atleta": "AKA"},
                      {"fotograma": 1600, "fase": "stoppage", "atleta": "AKA"}]
    assert all(f.athlete == "AKA" and f.round == 1 for f in filas)


def test_el_karate_tiene_cuatro_teclas_de_fase_y_ninguna_letra():
    from karlos_core.tiempo_movimiento import letras_de_fase, teclas_de_fase
    catalogo.establecer("karate")
    assert catalogo.paquete("karate").tiempo_movimiento() is not None
    assert sorted(teclas_de_fase()) == ["1", "2", "3", "4"]
    assert letras_de_fase() == ()


def _pulsar(c, tecla, modificador=Qt.NoModifier):
    QTest.keyClick(c.window, tecla, modificador)
    QApplication.processEvents()


def test_las_diez_cifras_tienen_atajo(c):
    teclas = {sh.key().toString() for sh in c.shortcuts._shortcuts}
    assert set("1234567890") <= teclas
    assert {sh.key().toString() for sh in c.shortcuts._atajos_digito} == set("1234567890")


def test_en_karate_las_diez_cifras_ya_son_tecnicas_y_no_se_anade_ninguna():
    from karlos_core.utils.config_loader import load_config
    cfg, _meta = load_config("karate")
    assert {str(t.shortcut) for t in cfg.techniques if t.shortcut} >= set("1234567890")


def test_el_arbol_se_contesta_con_las_teclas_de_verdad(c):
    _analisis(c, "technical_tactical")
    c.video_manager.goto(1500)
    _pulsar(c, Qt.Key_2)
    assert c._arbol is not None and len(c._arbol.respuestas()) == 1
    _pulsar(c, Qt.Key_1)
    _pulsar(c, Qt.Key_3)
    assert len(c._arbol.respuestas()) == 3


def test_las_fases_se_marcan_con_1_2_y_3_de_verdad(c):
    _analisis(c, "time_motion")
    c.video_manager.goto(900)
    _pulsar(c, Qt.Key_F)
    assert c._asaltos.inicio(1) == 900
    for frame, tecla in ((1000, Qt.Key_1), (1200, Qt.Key_2), (1400, Qt.Key_3)):
        c.video_manager.goto(frame)
        _pulsar(c, tecla)
    assert c._fases.marcas == [(1000, "fighting"), (1200, "non_fighting"), (1400, "stoppage")]
    c.window.log_compacto._lista.setFocus()
    QApplication.processEvents()
    c.video_manager.goto(1600)
    _pulsar(c, Qt.Key_1)
    assert c._fases.marcas[-1] == (1600, "fighting")
    _pulsar(c, Qt.Key_C, Qt.ShiftModifier)
    assert c._fases.marcas[-1] == (1400, "stoppage")
    _analisis(c, "complete")
    assert not c._en_modo_fases()


def test_no_tecnico_tactico_nao_ha_fim(c):
    mensajes = []
    c.window.set_status_message = lambda m: mensajes.append(m)
    _analisis(c, "technical_tactical")
    vp = c.window.video_panel
    assert vp.btn_mark_start.isVisible() and not vp.btn_mark_end.isVisible()
    antes = len(c.window.table_view.records)
    c.video_manager.goto(1500)
    _pulsar(c, Qt.Key_O)
    assert len(c.window.table_view.records) == antes and any("não há fim" in m for m in mensajes)
    _pulsar(c, Qt.Key_2)
    c.video_manager.goto(1700)
    _pulsar(c, Qt.Key_O)
    for clave in ("F:CIRCULAR KICKS", "K:Bandal-chagi", "L:Rear Leg", "S:Right", "Z:Head", "R:Score"):
        c._guia_elegir(clave)
    QApplication.processEvents()
    fila = c.window.table_view.records[-1]
    assert len(c.window.table_view.records) == antes + 1
    assert (fila.f_start, fila.f_end) == (1500, 1500)
    assert fila.duration_s is None
    _analisis(c, "complete")
    assert vp.btn_mark_end.isVisible()


def test_las_fases_de_antes_sin_atleta_no_se_pierden(c):
    from karlos_core.models.annotation import Annotation
    mensajes = []
    c.window.set_status_message = lambda m: mensajes.append(m)
    _analisis(c, "time_motion")
    for ini, fin, fase in ((1000, 1299, "non_fighting"), (1300, 1599, "fighting"), (1600, 1600, "stoppage")):
        c.window.table_view.add_annotation(Annotation(
            athlete="", category="PHASE", subcategory="PHASE", technique=fase,
            f_start=ini, f_end=fin, duration_s=(fin - ini) / c.video_manager.fps, round=1))
    c._sincronizar_fases(); c._anunciar_analisis()
    assert c._fases.marcas == [(1000, "non_fighting"), (1300, "fighting"), (1600, "stoppage")]
    assert any("Bout (both)" in m and "3" in m for m in mensajes)
    _abrir_asalto(c, 1900)
    c.video_manager.goto(2000); c._marcar_fase("fighting")
    filas = c.window.table_view.records
    assert sum(1 for r in filas if r.category == "PHASE" and r.athlete == "") == 3
    assert c._fases.marcas == [(2000, "fighting")]
    from openpyxl import Workbook
    from karlos_core.tests.apoyo_libro import hoja_tiempo as hoja_excel
    libro = Workbook()
    hoja_excel(libro.active, filas, [{"asalto": 1, "inicio": 1000, "fin": 4600}],
               c._fases_a_lista(), c.video_manager.fps, 2.0)
    atletas = {f[0] for f in libro.active.iter_rows(values_only=True)}
    assert "Bout (both)" in atletas and "Chung" in atletas


def test_los_asaltos_se_ven_en_el_panel_de_fases(c, monkeypatch):
    from karlos_core.utils.i18n import I18n
    from karlos_core.views.fight_end_popup import FightEndPopup
    monkeypatch.setattr(FightEndPopup, "exec", lambda self: None)
    t, panel = I18n().t, c.window.panel_fases
    uno = t("tm.asalto_corto", n="1")
    _analisis(c, "time_motion")
    pastillas = lambda: [p.text() for p in panel._pastillas if p.isVisible()]
    assert len(pastillas()) == 3 and all(t("tm.asalto_tecla_f") in p for p in pastillas())
    assert panel._guia.text() == t("tm.guia_abrir", n="1", total="3")
    _marcar(c, 1000, "F")
    assert pastillas()[0].startswith(f"{uno}  ●")
    assert panel._guia.text().startswith(t("tm.guia_cerrar", n="1", desde="0:33")[:20])
    _marcar(c, 4600, "G")
    assert pastillas()[0].startswith(f"{uno}  ✓")
    assert panel._guia.text() == t("tm.guia_abrir", n="2", total="3")
    assert c.window.video_panel.timeline._asaltos == [(1, 1000, 4600)]
    _marcar(c, 5200, "F"); _marcar(c, 8000, "G")
    _marcar(c, 8600, "F"); _marcar(c, 11000, "G")
    assert all("✓" in p for p in pastillas())
    assert panel._guia.text() == t("tm.guia_hechos_atleta", total="3", atleta="Chung")
    assert len(c.window.video_panel.timeline._asaltos) == 3


def _combate_en_el_hub(c, tmp_path):
    from karlos_core.models.state import FightSession
    video = tmp_path / VIDEO.name
    video.symlink_to(VIDEO.resolve())
    c.sessions = [FightSession(id=1, video_path=str(video), video_name=video.name,
                               status="Pending", fps=c.video_manager.fps)]
    c._on_session_selected(0)
    QApplication.processEvents()
    return video


def _tres_asaltos(c, inicios, fases):
    for (ini, fin), suyas in zip(inicios, fases):
        _marcar(c, ini, "F")
        for frame, fase in suyas:
            c.video_manager.goto(frame); c._marcar_fase(fase)
        _marcar(c, fin, "G")


def test_el_rojo_marca_sus_asaltos_desde_el_1_y_nada_se_duplica_al_reabrir(c, monkeypatch, tmp_path):
    from karlos_core.views.fight_end_popup import FightEndPopup
    monkeypatch.setattr(FightEndPopup, "exec", lambda self: None)
    _combate_en_el_hub(c, tmp_path)
    _analisis(c, "time_motion")
    c.window.annotation_panel.set_athlete("AKA"); QApplication.processEvents()
    azul_asaltos = ((1000, 4600), (5200, 8000), (8600, 11000))
    azul = ([(1000, "non_fighting"), (1200, "fighting"), (1500, "non_fighting")],
            [(5200, "non_fighting"), (5600, "fighting"), (6000, "stoppage")],
            [(8600, "non_fighting"), (9000, "fighting")])
    _tres_asaltos(c, azul_asaltos, azul)
    c._on_analyze_other_direct(); QApplication.processEvents()
    assert c.window.annotation_panel.athlete == "AO"
    assert c._asaltos.marcados == 0 and c._asaltos.en_curso == 1
    rojo_asaltos = ((990, 4590), (5210, 7990), (8610, 10990))
    rojo = ([(990, "non_fighting"), (1300, "fighting")],
            [(5210, "non_fighting"), (5700, "fighting"), (6100, "non_fighting")],
            [(8610, "non_fighting"), (9100, "fighting"), (9500, "stoppage")])
    _tres_asaltos(c, rojo_asaltos, rojo)
    assert [c._asaltos_del("AO").inicio(n) for n in (1, 2, 3)] == [990, 5210, 8610]
    assert [c._asaltos_del("AKA").inicio(n) for n in (1, 2, 3)] == [1000, 5200, 8600]
    marcadas = sum(len(x) for x in azul + rojo)
    fases = lambda: [r for r in c.window.table_view.records if r.category == "PHASE"]
    assert len(fases()) == marcadas
    for _ in range(2):
        c._save_session(); c._on_back_to_hub(); c._on_session_selected(0)
        QApplication.processEvents()
        assert len(fases()) == marcadas
    assert [c._asaltos_del("AKA").inicio(n) for n in (1, 2, 3)] == [1000, 5200, 8600]
    assert [c._asaltos_del("AO").inicio(n) for n in (1, 2, 3)] == [990, 5210, 8610]
    from karlos_core.models.state import FightSession
    sesion = FightSession(id=1, video_path=c._video_path, status="In Progress",
                          bout_metadata=dict(c._bout_info),
                          annotations=list(c.window.table_view.records), fps=c.video_manager.fps)
    ruta = tmp_path / "combate.xlsx"
    assert c._export_session(sesion, ruta, fight_start=990, fight_end=11000, fight_duration=330.0)
    from karlos_core.tests.apoyo_libro import celdas, filas as filas_libro
    filas = filas_libro(ruta)
    assert {f["phase"] for f in filas} == {"Round_1", "Round_2", "Round_3"}
    atletas = [f["athlete"] for f in filas]
    assert atletas == ["Chung"] * sum(len(x) for x in azul) + ["Hong"] * sum(len(x) for x in rojo)
    rondas_azul = [f["phase"] for f in filas if f["athlete"] == "Chung"]
    assert rondas_azul == sorted(rondas_azul)
    datos = celdas(ruta)
    assert [f["athlete"] for f in datos["tm_intervals"]] == sorted((f["athlete"] for f in datos["tm_intervals"]),
                                                                   key=["Chung", "Hong"].index)
    assert {(f["athlete"], f["round"]) for f in datos["tm_intervals"]} == {
        (a, n) for a in ("Chung", "Hong") for n in (1, 2, 3)}
    marcadas_azul = [f for f in datos["tm_rounds"] if f["athlete"] == "Chung" and f["scope"] == "round"
                     and f["source"] == "marked"]
    totales = [f["round"] for f in marcadas_azul if f["marked_intervals_total_s"] is not None]
    assert totales == [1, 2, 3]
    pausas = [f["pause_after_s"] for f in marcadas_azul if f["pause_after_s"] is not None]
    assert len(pausas) == 2


def test_un_combate_de_antes_con_fases_dobles_se_limpia_al_abrirlo(c, tmp_path):
    import json
    from karlos_core.models.annotation import Annotation
    video = _combate_en_el_hub(c, tmp_path)
    _analisis(c, "time_motion")
    c._save_session()
    c._on_back_to_hub()
    ruta = next((Path(video).parent / ".karlos_sessions").glob("*.karlos"))
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    fila = lambda atleta, ini, fin, fase, rnd: c.session_manager._annotation_to_dict(Annotation(
        athlete=atleta, category="PHASE", subcategory="PHASE", technique=fase,
        f_start=ini, f_end=fin, duration_s=(fin - ini) / 30.0, round=rnd)) \
        if hasattr(c.session_manager, "_annotation_to_dict") else {
        "athlete": atleta, "category": "PHASE", "subcategory": "PHASE", "technique": fase,
        "f_start": ini, "f_end": fin, "duration_s": (fin - ini) / 30.0, "round": rnd}
    unicas = [("AKA", 1000, 1199, "non_fighting", 1), ("AKA", 1200, 1499, "fighting", 1),
              ("AO", 990, 1299, "non_fighting", 1), ("AO", 1300, 1600, "fighting", 1)]
    datos["annotations"] = [fila(*u) for u in unicas] + [fila(*u[:4], 3) for u in unicas]
    datos["fases"] = [{"fotograma": u[1], "fase": u[3], "atleta": u[0]} for u in unicas] * 2
    datos["asaltos"] = [{"asalto": 1, "inicio": 990, "fin": 4600},
                        {"asalto": 2, "inicio": None, "fin": None}, {"asalto": 3, "inicio": None, "fin": None}]
    datos.pop("asaltos_por_atleta", None)
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    c._on_session_selected(0); QApplication.processEvents()
    fases = sorted((r.athlete, r.f_start, r.technique) for r in c.window.table_view.records
                   if r.category == "PHASE")
    assert fases == sorted((u[0], u[1], u[3]) for u in unicas)
    assert all(r.round == 1 for r in c.window.table_view.records if r.category == "PHASE")
    assert c._asaltos_del("AKA").inicio(1) == 990
    c.window.annotation_panel.set_athlete("AO"); QApplication.processEvents()
    assert c._asaltos.inicio(1) == 990


def test_el_numero_de_asaltos_sale_de_los_datos_del_combate(c, monkeypatch):
    from karlos_core.views.fight_end_popup import FightEndPopup
    monkeypatch.setattr(FightEndPopup, "exec", lambda self: None)
    _analisis(c, "time_motion")
    assert c._asaltos.total == 3
    c._bout_info["num_rounds"] = "2"
    c._ajustar_total_de_asaltos(); QApplication.processEvents()
    assert c._asaltos.total == 2
    panel = c.window.panel_fases
    c._refrescar_panel_fases()
    assert len([p for p in panel._pastillas if p.isVisible()]) == 2
    _marcar(c, 1000, "F"); _marcar(c, 4600, "G")
    _marcar(c, 5200, "F"); _marcar(c, 8000, "G")
    assert c._asaltos.marcados == 2 == c._asaltos.total


def test_cerrado_el_ultimo_asalto_el_dialogo_no_ofrece_otro_ni_mueve_el_combate(c, monkeypatch):
    from PySide6.QtWidgets import QPushButton
    from karlos_core.utils.i18n import I18n
    from karlos_core.views.fight_end_popup import FightEndPopup
    abiertos = []
    monkeypatch.setattr(FightEndPopup, "exec", lambda self: abiertos.append(self))
    c._bout_info["num_rounds"] = "3"
    _marcar(c, 1000, "F")
    _anotar(c, 2000, 2030, ["D:Dodge"])
    c.window.annotation_panel.set_athlete("AO"); QApplication.processEvents()
    _anotar(c, 2100, 2130, ["D:Dodge"])
    _marcar(c, 4600, "G")
    for ini, fin in ((5200, 8000), (8600, 11000)):
        _marcar(c, ini, "F"); _marcar(c, fin, "G")
    assert len(abiertos) == 1
    t = I18n().t
    textos = [b.text() for b in abiertos[0].findChildren(QPushButton) if b.text()]
    assert textos == [t("fightend.next_fight"), t("fightend.save")]
    vm = c.video_manager
    antes = (vm.fight_start, vm.fight_end, c._bout_info.get("current_round"))
    assert antes[:2] == (1000, 11000)
    abiertos[0].accept(); QApplication.processEvents()
    assert (vm.fight_start, vm.fight_end, c._bout_info.get("current_round")) == antes
    assert [(c._asaltos.inicio(n), c._asaltos.fin(n)) for n in (1, 2, 3)] == \
        [(1000, 4600), (5200, 8000), (8600, 11000)]


def test_f_con_los_asaltos_cerrados_no_pisa_el_ultimo(c, monkeypatch):
    from karlos_core.views.fight_end_popup import FightEndPopup
    monkeypatch.setattr(FightEndPopup, "exec", lambda self: None)
    mensajes = []
    c.window.set_status_message = lambda m: mensajes.append(m)
    _analisis(c, "technical_tactical")
    for ini, fin in ((1000, 4600), (5200, 8000), (8600, 11000)):
        _marcar(c, ini, "F"); _marcar(c, fin, "G")
    _marcar(c, 500, "F")
    assert [c._asaltos.inicio(n) for n in (1, 2, 3)] == [1000, 5200, 8600]
    assert any("[F]" in m and "[G]" in m for m in mensajes)
    _marcar(c, 1010, "F")
    assert c._asaltos.inicio(1) == 1010


def test_una_fase_fuera_de_un_asalto_no_se_marca(c):
    _analisis(c, "time_motion")
    mensajes = []
    c.window.set_status_message = lambda m: mensajes.append(m)
    c.video_manager.goto(500); c._marcar_fase("fighting")
    assert c._fases.vacias and any("assalto 1" in m for m in mensajes)
    _marcar(c, 1000, "F"); _marcar(c, 4600, "G")
    c.video_manager.goto(4800); c._marcar_fase("fighting")
    assert c._fases.vacias
    c.video_manager.goto(1200); c._marcar_fase("fighting")
    assert c._fases.marcas == [(1200, "fighting")]


def _mensajes(c):
    vistos = []
    c.window.set_status_message = lambda m: vistos.append(m)
    c.fight_controller.asalto_rechazado.disconnect()
    c.fight_controller.asalto_rechazado.connect(c.window.set_status_message)
    return vistos


def test_los_asaltos_se_marcan_en_orden_y_uno_cerrado_no_se_pisa(c, monkeypatch):
    from karlos_core.views.fight_end_popup import FightEndPopup
    monkeypatch.setattr(FightEndPopup, "exec", lambda self: None)
    _analisis(c, "time_motion")
    vistos = _mensajes(c)
    a = lambda: c._asaltos
    _marcar(c, 1000, "F"); _marcar(c, 4600, "G")
    _marcar(c, 4500, "F")
    assert a().inicio(2) is None and a().inicio(1) == 1000
    assert "2:33" in vistos[-1] or "2" in vistos[-1]
    _marcar(c, 5200, "F")
    assert a().inicio(2) == 5200
    _marcar(c, 6000, "F")
    assert a().inicio(2) == 5200 and a().inicio(3) is None
    _marcar(c, 5100, "F")
    assert a().inicio(2) == 5100
    _marcar(c, 5050, "G")
    assert a().fin(2) is None
    _marcar(c, 4000, "G")
    assert a().fin(1) == 4600 and a().fin(2) is None
    _marcar(c, 8000, "G")
    assert a().fin(2) == 8000


def test_un_asalto_se_corrige_eligiendo_su_pastilla_sin_dejar_fases_fuera(c, monkeypatch):
    from karlos_core.views.fight_end_popup import FightEndPopup
    monkeypatch.setattr(FightEndPopup, "exec", lambda self: None)
    _analisis(c, "time_motion")
    vistos = _mensajes(c)
    _marcar(c, 1000, "F")
    for f, fase in ((1000, "non_fighting"), (1200, "fighting"), (1500, "non_fighting")):
        c.video_manager.goto(f); c._marcar_fase(fase)
    _marcar(c, 4600, "G")
    ultima = c._filas_de_fase()[-1][1]
    assert ultima.f_end == 4600
    panel = c.window.panel_fases
    panel.asalto_pulsado.emit(1); QApplication.processEvents()
    assert c.fight_controller.asalto_elegido == 1 and c.video_manager.current_frame == 1000
    _marcar(c, 1100, "F")
    assert c._asaltos.inicio(1) == 1000
    _marcar(c, 950, "F")
    assert c._asaltos.inicio(1) == 950
    _marcar(c, 1400, "G")
    assert c._asaltos.fin(1) == 4600
    _marcar(c, 4700, "G")
    assert c._asaltos.fin(1) == 4700
    assert c._filas_de_fase()[-1][1].f_end == 4700
    panel.asalto_pulsado.emit(1); QApplication.processEvents()
    assert c.fight_controller.asalto_elegido == 0
    _marcar(c, 5200, "F"); _marcar(c, 8000, "G")
    panel.asalto_pulsado.emit(2); panel.borrar_asalto_pedido.emit(2); QApplication.processEvents()
    assert c._asaltos.inicio(2) is None
    panel.asalto_pulsado.emit(1); panel.borrar_asalto_pedido.emit(1); QApplication.processEvents()
    assert c._asaltos.inicio(1) == 950


def test_el_numero_de_asaltos_se_elige_en_el_panel(c):
    _analisis(c, "time_motion")
    vistos = _mensajes(c)
    panel = c.window.panel_fases
    panel.numero_de_asaltos.emit(2); QApplication.processEvents()
    assert c._asaltos.total == 2 and c._bout_info["num_rounds"] == "2"
    assert len([p for p in panel._pastillas if p.isVisible()]) == 2
    panel.numero_de_asaltos.emit(3); QApplication.processEvents()
    assert c._asaltos.total == 3
    _marcar(c, 1000, "F"); _marcar(c, 4600, "G"); _marcar(c, 5200, "F"); _marcar(c, 8000, "G")
    _marcar(c, 8600, "F")
    panel.numero_de_asaltos.emit(2); QApplication.processEvents()
    assert c._asaltos.total == 3
    assert any("3" in m for m in vistos[-1:])


def test_en_la_pasada_de_fases_el_registro_es_del_atleta_que_se_anota(c):
    _analisis(c, "time_motion")
    _marcar(c, 1000, "F")
    c.video_manager.goto(1100); c._marcar_fase("fighting")
    c.window.annotation_panel.set_athlete("AO"); QApplication.processEvents()
    _marcar(c, 990, "F")
    c.video_manager.goto(1150); c._marcar_fase("non_fighting")
    lista = c.window.log_compacto._lista
    registros = c.window.table_view.records
    atletas = {registros[lista.item(i).data(Qt.UserRole)].athlete for i in range(lista.count())}
    assert atletas == {"AO"}
    assert "Hong" in c.window.log_compacto._titulo.text()


def test_export_escribe_tambien_el_excel_con_un_luchador_a_cada_lado(c, monkeypatch, tmp_path):
    from PySide6.QtWidgets import QFileDialog
    from openpyxl import load_workbook
    from karlos_core.views.fight_end_popup import FightEndPopup
    monkeypatch.setattr(FightEndPopup, "exec", lambda self: None)
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: None))
    _analisis(c, "time_motion")
    for atleta, (ini, fin) in (("AKA", (1000, 4600)), ("AO", (990, 4590))):
        c.window.annotation_panel.set_athlete(atleta); QApplication.processEvents()
        _marcar(c, ini, "F")
        c.video_manager.goto(ini + 100); c._marcar_fase("fighting")
        c.video_manager.goto(ini + 400); c._marcar_fase("non_fighting")
        _marcar(c, fin, "G")
    destino = tmp_path / "combate.xlsx"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(destino), "")))
    c._export_xlsx()
    assert destino.exists() and [p.name for p in tmp_path.glob("combate*")] == ["combate.xlsx"]
    hoja = load_workbook(destino)["tm_intervals"]
    nomes = [c.value for c in hoja[1]]
    atletas = [hoja.cell(r, nomes.index("athlete") + 1).value for r in range(2, hoja.max_row + 1)]
    lados = [hoja.cell(r, nomes.index("athlete_side") + 1).value for r in range(2, hoja.max_row + 1)]
    assert set(zip(lados, atletas)) == {("A", "Chung"), ("B", "Hong")} and atletas == sorted(atletas)


def test_con_dos_asaltos_cada_atleta_marca_inicio_y_final_de_los_dos(c, monkeypatch, tmp_path):
    from karlos_core.views.fight_end_popup import FightEndPopup
    abiertos = []
    monkeypatch.setattr(FightEndPopup, "exec", lambda self: abiertos.append(self))
    _combate_en_el_hub(c, tmp_path)
    _analisis(c, "time_motion")
    c.window.annotation_panel.set_athlete("AKA"); QApplication.processEvents()
    c.window.panel_fases.numero_de_asaltos.emit(2); QApplication.processEvents()
    assert c._asaltos.total == 2
    _tres_asaltos(c, ((1000, 4600), (5200, 8000)),
                  ([(1000, "non_fighting"), (1300, "fighting")], [(5200, "non_fighting"), (5600, "fighting")]))
    assert len(abiertos) == 1
    c._on_analyze_other_direct(); QApplication.processEvents()
    assert c._asaltos.total == 2 and c._asaltos.marcados == 0
    _tres_asaltos(c, ((990, 4590), (5210, 7990)),
                  ([(990, "non_fighting"), (1400, "fighting")], [(5210, "non_fighting"), (5800, "fighting")]))
    assert [(c._asaltos_del("AO").inicio(n), c._asaltos_del("AO").fin(n)) for n in (1, 2)] == \
        [(990, 4590), (5210, 7990)]
    assert [(c._asaltos_del("AKA").inicio(n), c._asaltos_del("AKA").fin(n)) for n in (1, 2)] == \
        [(1000, 4600), (5200, 8000)]
    c._save_session(); c._on_back_to_hub(); c._on_session_selected(0); QApplication.processEvents()
    assert c._asaltos.total == 2 and c._bout_info.get("num_rounds") == "2"
    filas = [r for r in c.window.table_view.records if r.category == "PHASE"]
    assert len(filas) == 8 and {r.round for r in filas} == {1, 2}


def test_chung_es_azul_y_hong_rojo_aunque_el_combate_se_guardara_al_reves(c):
    from karlos_core.views.bout_info_popup import BoutInfoPopup, colores_de_esquinas
    azul, rojo = colores_de_esquinas({}, "taekwondo")
    popup = BoutInfoPopup("Chung", "Hong", sport_id="taekwondo")
    popup._on_save()
    assert (popup.bout_info["athlete_a_color"], popup.bout_info["athlete_b_color"]) == (azul, rojo)
    assert azul != rojo and azul == colores_de_esquinas({}, "karate")[1]
    c._bout_info.update(athlete_a_color=rojo, athlete_b_color=azul)
    c._sync_corner_colors()
    assert (c._bout_info["athlete_a_color"], c._bout_info["athlete_b_color"]) == (azul, rojo)


def test_el_karate_sigue_con_aka_rojo():
    from karlos_core.views.bout_info_popup import BoutInfoPopup
    catalogo.establecer("karate")
    popup = BoutInfoPopup("AKA", "AO", sport_id="karate")
    popup._on_save()
    assert popup.bout_info["athlete_a_color"] == "#D32F2F" and popup.bout_info["athlete_b_color"] == "#1976D2"


def test_en_todas_las_pasadas_el_scrubber_es_fino_y_la_lupa_se_ve(c):
    _analisis(c, "time_motion")
    QApplication.processEvents()
    vp = c.window.video_panel
    assert vp.timeline.height() == 34 and vp.zoom_bar.isVisible()
    _analisis(c, "technical_tactical")
    assert vp.timeline.height() == 34


def test_la_pausa_entre_asaltos_sale_sola_en_la_matriz(c, monkeypatch, tmp_path):
    from openpyxl import load_workbook
    from karlos_core.views.fight_end_popup import FightEndPopup
    from karlos_core.tiempo_movimiento import pausas
    monkeypatch.setattr(FightEndPopup, "exec", lambda self: None)
    _analisis(c, "time_motion")
    c.window.panel_fases.numero_de_asaltos.emit(2); QApplication.processEvents()
    _tres_asaltos(c, ((1000, 4600), (6800, 9000)),
                  ([(1000, "non_fighting"), (1300, "fighting")], [(6800, "non_fighting"), (7200, "fighting")]))
    fps = c.video_manager.fps
    esperado = (6800 - 4600 - 1) / fps
    assert pausas(c._asaltos_para_informe(), "AKA", fps) == {1: esperado}
    from karlos_core.models.state import FightSession
    sesion = FightSession(id=1, video_path=c._video_path, status="In Progress",
                          bout_metadata=dict(c._bout_info),
                          annotations=list(c.window.table_view.records), fps=fps)
    xlsx = tmp_path / "c.xlsx"
    assert c._export_session(sesion, xlsx, fight_start=1000, fight_end=9000, fight_duration=260.0)
    from karlos_core.tests.apoyo_libro import celdas
    rondas = [f for f in celdas(xlsx)["tm_rounds"] if f["athlete"] == "Chung" and f["scope"] == "round"
              and f["source"] == "marked"]
    com_pausa = [(f["round"], f["pause_after_s"]) for f in rondas if f["pause_after_s"] is not None]
    assert com_pausa == [(1, round(esperado, 2))]
    assert [f["round"] for f in rondas] == [1, 2]
