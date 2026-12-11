from __future__ import annotations

import re
from pathlib import Path

import pytest

from karlos_core import catalogo
from karlos_core.config import SPORTS

OTROS = ("taekwondo", "box", "kickboxing")

_AO = re.compile(r"\bAO\b")
KARATE = re.compile(
    r"\b(aka|yuko|waza(?:-ari)?|ippon|senshu|chui|hansoku|shikkaku|kiken|hantei|"
    r"jogai|mubobi|tsuki|zuki|geri|mawashi|kizami|gyaku|uraken|jodan|chudan|gedan|"
    r"atoshi\s*-?baraku|wkf|kumite|karate|karateka|yame|yme|hajime|shobu|tatami|dojo)\b", re.I)


def _del_karate(texto: str):
    texto = re.sub(r"\{[^}]*\}", " ", texto)
    yield from KARATE.finditer(texto)
    yield from _AO.finditer(texto)


def _valores(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from _valores(v)
    elif isinstance(x, (list, tuple)):
        for v in x:
            yield from _valores(v)


def _tecnicas(cfg):
    return [t for c in cfg["taxonomy"] for t in c["techniques"]]


def _de(cfg, nombre_categoria):
    return next(c for c in cfg["taxonomy"] if c["name"] == nombre_categoria)


def _con_su_edicion(deporte, monkeypatch):
    from karlos_core import catalogo
    catalogo.establecer(deporte)


def _parada(tipo):
    from karlos_core.models.annotation import Annotation
    return Annotation(athlete="AKA", category="REFEREE STOP", subcategory="REFEREE STOP",
                      technique=f"Referee Stop - {tipo}")


@pytest.mark.parametrize("deporte", OTROS)
def test_ningun_termino_del_karate_en_su_configuracion_ni_en_sus_textos(deporte):
    p = catalogo.paquete(deporte)
    textos = list(_valores(SPORTS[deporte])) + list(_valores(p.textos()))
    sueltos = sorted({m.group(0) for t in textos for m in _del_karate(t)})
    assert not sueltos


@pytest.mark.parametrize("deporte", OTROS)
def test_abreviaturas_unicas_y_sin_restos_de_otros_deportes(deporte):
    cfg = SPORTS[deporte]
    restos = {"YME", "CAI", "AGA", "LIM", "DIR", "CRZ", "GAN", "ESL", "PEN", "PAS", "SEP", "CUE"}
    tecnicas = [t["abbr"] for t in _tecnicas(cfg)]
    paradas = [s["abbr"] for s in cfg["referee_stop_types"]]
    for lista in (tecnicas, paradas):
        assert len(lista) == len(set(lista))
        assert not set(lista) & restos
        assert all(re.fullmatch(r"[A-Z0-9]{2,4}|N/I", a) for a in lista)


def _teclas_del_programa() -> set[str]:
    fuente = (Path(__file__).resolve().parents[1] / "controllers" / "shortcut_controller.py").read_text(
        encoding="utf-8")
    return (set(re.findall(r'QKeySequence\("([A-Z])"\)', fuente))
            | set(re.findall(r'_tecla_paso\(win, ctx, "([A-Z])"', fuente)))


@pytest.mark.parametrize("deporte", OTROS)
def test_sus_teclas_no_chocan_con_las_del_programa_ni_entre_si(deporte):
    reservadas = _teclas_del_programa()
    assert {"I", "O", "J", "L", "K", "F"} <= reservadas
    teclas = [t["shortcut"] for t in _tecnicas(SPORTS[deporte]) if t["shortcut"]]
    assert len(teclas) == len(set(teclas))
    assert not set(teclas) & reservadas


@pytest.mark.parametrize("deporte", OTROS)
def test_las_paradas_abren_la_ventana_de_paradas(deporte):
    cfg = SPORTS[deporte]
    paradas = [t["name"] for c in cfg["taxonomy"] if c["category"] == "REFEREE STOP"
               for t in c["techniques"]]
    assert paradas == ["Referee Stop"]


class TestWorldTaekwondo:
    cfg = SPORTS["taekwondo"]

    def test_los_puntos_vigentes_y_su_tecla(self):
        puntos = {c: v["points"] for c, v in self.cfg["scoring"].items()}
        assert puntos == {"6_PTS": 6, "4_PTS": 4, "3_PTS": 3, "2_PTS": 2, "1_PT": 1, "NO_PT": 0}
        for v in self.cfg["scoring"].values():
            assert v["shortcut"] == str(v["points"])

    def test_cada_grupo_de_patadas_sugiere_lo_que_vale(self):
        assert _de(self.cfg, "TURNING KICKS")["scoring_rules"] == {"Head": "6_PTS", "Trunk": "4_PTS"}
        for grupo in ("CIRCULAR KICKS", "LINEAR KICKS"):
            assert _de(self.cfg, grupo)["scoring_rules"] == {"Head": "3_PTS", "Trunk": "2_PTS"}
        assert _de(self.cfg, "PUNCHES")["scoring_rules"] == {"Trunk": "1_PT"}

    def test_chung_azul_y_hong_rojo(self):
        assert (self.cfg["sport"]["athlete_a_label"], self.cfg["sport"]["athlete_b_label"]) == ("Chung", "Hong")
        assert (self.cfg["colors"]["aka"], self.cfg["colors"]["ao"]) == ("#4384E6", "#E5534B")

    def test_al_mejor_de_tres_asaltos_de_dos_minutos(self):
        r = self.cfg["rules"]
        assert (r["rounds"], r["round_s"], r["rest_s"]) == (3, 120, 60)

    def test_el_gam_jeom_es_la_unica_sancion(self):
        from karlos_core.models.annotation import Annotation
        p = catalogo.paquete("taekwondo")
        assert len(p.reglamento.escalera_de_faltas) == 5
        assert p.es_sancion(_parada("Gam-jeom"))
        assert p.es_sancion(_parada("Gam-jeom (passivity, last 10 s)"))
        punto = Annotation(athlete="AO", category="REFEREE STOP", subcategory="Gam-jeom",
                           technique="Gam-jeom (1 point for opponent)", score="1_PT")
        assert not p.es_sancion(punto) and not p.es_sancion(_parada("Kal-yeo"))

    def test_el_gam_jeom_da_uno_y_dos_solo_por_pasividad_al_final(self):
        from karlos_core.controllers.annotation_flow_controller import puntos_del_gam_jeom
        cfg = self.cfg["gam_jeom"]
        assert puntos_del_gam_jeom("Gam-jeom", cfg) == ("1_PT", "Gam-jeom (1 point for opponent)")
        codigo, rotulo = puntos_del_gam_jeom("Gam-jeom (passivity, last 10 s)", cfg)
        assert codigo == "2_PTS" and "2 points" in rotulo

    def test_salirse_o_agarrar_son_motivos_y_no_paradas(self):
        tipos = [s["name"] for s in self.cfg["referee_stop_types"]]
        assert tipos == ["Kal-yeo", "Gam-jeom", "Gam-jeom (passivity, last 10 s)",
                         "Knock Down", "Kye-shi", "IVR",
                         "Instruments Not Working"]
        actos = [t["name"] for t in _de(self.cfg, "PROHIBITED ACTS")["techniques"]]
        assert "Crossing the Boundary Line" in actos and "Grabbing or Pushing" in actos
        assert "Falling Down" in actos

    def test_las_tecnicas_con_la_romanizacion_del_kukkiwon(self):
        nombres = {t["name"] for t in _tecnicas(self.cfg)}
        assert {"Dollyeo-chagi", "Naeryeo-chagi", "Huryeo-chagi", "Jireugi", "Narae-chagi",
                "Dwi-huryeo-chagi"} <= nombres
        assert not nombres & {"Jirugi (Punch)", "Naeryo Chagi", "Hooryo Chagi",
                              "Doobal Dangsung Chagi", "Momdollyo Chagi (Spinning)"}

    def test_lo_primero_de_cada_ataque_es_tactico(self):
        tactica = ["Direct Attack", "Indirect Attack", "Melee", "Correction",
                   "Anticipatory Counterattack", "Simultaneous Counterattack",
                   "Subsequent Counterattack", "Cut"]
        ataques = [t for c in self.cfg["taxonomy"] if c["category"] == "ATTACK"
                   for t in c["techniques"]]
        assert ataques
        for t in ataques:
            dimensiones = list(t["levels_config"])
            assert dimensiones[0] == "Action"
            assert t["levels_config"]["Action"] == tactica
            if t["name"] != "No Technique":
                assert "Target" in dimensiones

    def test_la_lateralidad_se_registra(self):
        por_nombre = {t["name"]: t for t in _tecnicas(self.cfg)}
        patada = por_nombre["Dollyeo-chagi"]["levels_config"]
        assert patada["Sidedness"] == ["Right", "Left", "Neutral"]
        assert patada["Stance"] == ["Front Leg", "Rear Leg"]
        assert "Stance" not in por_nombre["Dwi-chagi"]["levels_config"]
        assert por_nombre["Dwi-chagi"]["levels_config"]["Sidedness"] == ["Right", "Left", "Neutral"]

    def test_las_defensas_tambien_registran_lo_suyo(self):
        por_nombre = {t["name"]: t for t in _tecnicas(self.cfg)}
        assert por_nombre["Arm Block"]["levels_config"] == {
            "Sidedness": ["Right", "Left", "Neutral"]}
        assert list(por_nombre["Leg Block"]["levels_config"]) == ["Stance", "Sidedness"]
        assert not por_nombre["Dodge"]["has_level"]
        assert "Cut Kick" not in por_nombre
        assert por_nombre["Dollyeo-chagi"]["levels_config"]["Action"][-1] == "Cut"

    def test_las_ocho_categorias_del_mundial(self):
        pesos = self.cfg["bout_info"]["weights"]
        senior = "Senior (17+)"
        assert pesos["Male"][senior] == ["-54 kg", "-58 kg", "-63 kg", "-68 kg", "-74 kg", "-80 kg", "-87 kg", "+87 kg"]
        assert pesos["Female"][senior] == ["-46 kg", "-49 kg", "-53 kg", "-57 kg", "-62 kg", "-67 kg", "-73 kg", "+73 kg"]

    def test_junior_y_cadete_tienen_sus_diez_categorias(self):
        b = self.cfg["bout_info"]
        pesos = b["weights"]
        assert set(b["age_categories"]) == set(pesos["Male"]) == set(pesos["Female"])
        for sexo in ("Male", "Female"):
            for edad in ("Junior (15-17)", "Cadet (12-14)"):
                assert len(pesos[sexo][edad]) == 10
        assert pesos["Male"]["Cadet (12-14)"][0] == "-33 kg"
        assert pesos["Female"]["Cadet (12-14)"][0] == "-29 kg"
        assert pesos["Male"]["Junior (15-17)"][-1] == "+78 kg"
        assert pesos["Female"]["Junior (15-17)"][-1] == "+68 kg"

    def test_las_duraciones_que_el_reglamento_permite(self):
        b = self.cfg["bout_info"]
        assert b["rounds"] == ["3", "2", "1"]
        assert b["round_duration"] == {"3": ["2 min", "1 min 30 s", "1 min"],
                                       "2": ["2 min"], "1": ["5 min"]}

    def test_las_competiciones_son_las_de_world_taekwondo(self):
        tipos = self.cfg["bout_info"]["competition_types"]
        assert tipos[:2] == ["Olympic Games", "Paralympic Games"]
        assert {"World Taekwondo Championships", "World Taekwondo Grand Prix Series",
                "World Taekwondo Grand Slam Champions Series",
                "World Taekwondo Cadet Championships"} <= set(tipos)
        assert not [t for t in tipos if "Poomsae" in t or "Virtual" in t]


class TestWakoK1:
    cfg = SPORTS["kickboxing"]

    def test_tres_asaltos_de_dos_minutos_y_las_disciplinas_de_ring(self):
        r = self.cfg["rules"]
        assert (r["rounds"], r["round_s"], r["rest_s"]) == (3, 120, 60)
        assert r["discipline"] == "K1 Style"
        b = self.cfg["bout_info"]
        assert b["disciplines"] == ["K1 Style", "Low Kick", "Full Contact"]
        assert b["rounds"] == ["3", "5"]
        assert b["round_duration"] == {"3": ["2 min", "3 min"], "5": ["3 min"]}
        assert b["competition_types"][-1] == "Professional"

    def test_esquina_roja_y_azul(self):
        assert (self.cfg["sport"]["athlete_a_label"], self.cfg["sport"]["athlete_b_label"]) == ("Red", "Blue")

    def test_cada_tecnica_limpia_vale_un_punto(self):
        assert {c: v["points"] for c, v in self.cfg["scoring"].items()} == \
            {"SCORED": 1, "BLOCKED": 0, "MISSED": 0, "FOUL": 0}

    def test_la_escalera_de_los_avisos_oficiales(self):
        p = catalogo.paquete("kickboxing")
        assert p.reglamento.escalera_de_faltas == (
            "OFFICIAL WARNING", "MINUS POINT 1", "MINUS POINT 2", "DISQUALIFICATION")
        assert p.es_sancion(_parada("Official Warning")) and p.es_sancion(_parada("Minus Point"))
        assert not p.es_sancion(_parada("Verbal Warning")) and not p.es_sancion(_parada("Break"))
        assert not p.es_sancion(_parada("Caution"))

    def test_las_paradas_con_las_voces_del_arbitro(self):
        tipos = [s["name"] for s in self.cfg["referee_stop_types"]]
        assert tipos == ["Break", "Knock Down", "Verbal Warning", "Official Warning", "Minus Point",
                         "Stop Time", "Medical Time", "Caution", "Disqualification"]

    def test_la_taxonomia(self):
        def nombres(grupo):
            return [t["name"] for t in _de(self.cfg, grupo)["techniques"]]
        assert nombres("PUNCHES") == ["Jab", "Cross", "Hook", "Uppercut", "Spinning Back Fist"]
        assert nombres("KICKS") == ["Roundhouse Kick", "Low Kick", "Front Kick", "Side Kick",
                                    "Heel Kick", "Spinning Back Kick", "Spinning Heel Kick",
                                    "Crescent Kick", "Axe Kick", "Jump Kick"]
        assert nombres("KNEES") == ["Front Knee", "Circular Knee", "Clinch Knee"]
        assert nombres("SWEEPS") == ["Foot Sweep"]
        assert nombres("DEFENSE") == ["Block", "Check", "Parry", "Slip", "Duck", "Lean Back", "Roll",
                                      "Step Back", "Leg Catch"]
        assert nombres("TACTICS") == ["Feint", "Clinch"]
        assert len(nombres("FOULS")) == 25 and "Clinching" in nombres("FOULS")
        assert "Grabbing the Leg" in nombres("FOULS")

    def test_las_dimensiones_de_cada_ataque(self):
        por_nombre = {t["name"]: t.get("levels_config", {}) for t in _tecnicas(self.cfg)}
        assert por_nombre["Jab"]["Stance"] == ["Lead"] and por_nombre["Cross"]["Stance"] == ["Rear"]
        for nombre in ("Hook", "Uppercut", "Roundhouse Kick", "Low Kick", "Front Kick", "Side Kick",
                       "Heel Kick", "Crescent Kick", "Axe Kick", "Front Knee", "Circular Knee"):
            assert por_nombre[nombre]["Stance"] == ["Lead", "Rear"]
        for nombre in ("Spinning Back Fist", "Spinning Back Kick", "Spinning Heel Kick", "Jump Kick",
                       "Clinch Knee", "Foot Sweep"):
            assert "Stance" not in por_nombre[nombre]
        for t in _de(self.cfg, "PUNCHES")["techniques"]:
            assert t["levels_config"]["Target"] == ["Head", "Torso"]
        assert por_nombre["Low Kick"]["Target"] == ["Legs"]
        assert por_nombre["Low Kick"]["Leg Zone"] == ["Outside Thigh", "Inside Thigh", "Calf"]
        for nombre in ("Heel Kick", "Spinning Heel Kick", "Jump Kick", "Front Knee", "Circular Knee",
                       "Clinch Knee"):
            assert por_nombre[nombre]["Target"] == ["Head", "Torso", "Legs"]
        assert "Target" not in por_nombre["Foot Sweep"]
        for c in self.cfg["taxonomy"]:
            if c["category"] == "ATTACK":
                for t in c["techniques"]:
                    assert t["levels_config"]["Action"] == ["Attack", "Counter", "Anticipation",
                                                            "Combination"]
        assert por_nombre["Feint"]["Limb"] == ["Hand", "Foot", "Body"]

    def test_el_vocabulario_del_ring(self):
        nombres = {t["name"] for t in _tecnicas(self.cfg)}
        assert {"Heel Kick", "Spinning Heel Kick", "Low Kick", "Check", "Slip", "Duck",
                "Lean Back"} <= nombres
        assert not nombres & {"Hook Kick", "Spinning Hook Kick", "Shin Block", "Teep", "Switch",
                              "Invitation", "Rear Straight", "Knee Strike"}

    def test_las_decisiones_y_las_guardias(self):
        b = self.cfg["bout_info"]
        assert [c for c, _ in b["decisions"]] == ["P", "KO", "TKO", "RSC", "RSC-H", "AB", "DISQ", "WO"]
        assert b["guards"] == ["Orthodox", "Southpaw", "Switch"]
        assert b["age_categories"][0].startswith("Younger Juniors")
        assert "Repechage" not in b["phases"] and "Bronze Medal" not in b["phases"]

    def test_los_pesos_de_ring(self):
        pesos = self.cfg["bout_info"]["weights"]
        assert (len(pesos["Male"]), len(pesos["Female"])) == (12, 7)
        assert pesos["Male"][-1] == "+91 kg" and pesos["Female"][-1] == "+70 kg"

    def test_cinco_asaltos_solo_de_tres_minutos(self):
        from PySide6.QtWidgets import QApplication

        from karlos_core.views.bout_info_popup import BoutInfoPopup
        QApplication.instance() or QApplication([])
        catalogo.establecer("kickboxing")
        v = BoutInfoPopup("Red", "Blue", sport_id="kickboxing")
        _elegir(v, "num_rounds", "3")
        assert _opciones(v, "round_duration") == ["2 min", "3 min"]
        _elegir(v, "num_rounds", "5")
        assert _opciones(v, "round_duration") == ["3 min"]
        assert _opciones(v, "discipline") == ["K1 Style", "Low Kick", "Full Contact"]
        assert "athlete_a_corner" not in v._combos


class TestWorldBoxing:
    cfg = SPORTS["box"]

    def test_tres_asaltos_de_tres_minutos(self):
        r = self.cfg["rules"]
        assert (r["rounds"], r["round_s"], r["rest_s"]) == (3, 180, 60)

    def test_no_hay_puntos_por_golpe_se_cuentan_los_conectados(self):
        assert {c: v["points"] for c, v in self.cfg["scoring"].items()} == \
            {"LANDED": 1, "BLOCKED": 0, "MISSED": 0}

    def test_el_tercer_warning_descalifica_y_la_caution_no_cuenta(self):
        p = catalogo.paquete("box")
        assert p.reglamento.escalera_de_faltas == ("WARNING 1", "WARNING 2", "DISQUALIFICATION")
        assert p.es_sancion(_parada("Warning"))
        assert not p.es_sancion(_parada("Caution"))

    def test_las_voces_y_la_cuenta(self):
        tipos = [s["name"] for s in self.cfg["referee_stop_types"]]
        assert tipos == ["Break", "Knockdown", "Standing Eight Count", "Caution", "Warning", "Time"]

    def test_los_seis_golpes_y_las_cinco_defensas(self):
        assert [t["name"] for t in _de(self.cfg, "PUNCHES")["techniques"]] == [
            "Jab", "Cross", "Lead Hook", "Rear Hook", "Lead Uppercut", "Rear Uppercut"]
        assert [t["shortcut"] for t in _de(self.cfg, "PUNCHES")["techniques"]] == list("123456")
        defensas = [t["name"] for c in self.cfg["taxonomy"] if c["category"] == "DEFENSE"
                    for t in c["techniques"]]
        assert defensas == ["Block", "Parry", "Slip", "Weave", "Footwork"]

    def test_sin_jerga_del_profesional(self):
        nombres = [t["name"] for t in _tecnicas(self.cfg)]
        assert "Rabbit Punch" not in nombres and "Back of Head or Neck" in nombres

    def test_las_diez_categorias_por_sexo(self):
        pesos = self.cfg["bout_info"]["weights"]
        assert (len(pesos["Elite Men"]), len(pesos["Elite Women"])) == (10, 10)


def _textos_visibles(w):
    from PySide6.QtWidgets import QAbstractButton, QComboBox, QLabel, QWidget
    salida = []
    for x in [w] + w.findChildren(QWidget):
        if x.isWindow() and x.windowTitle():
            salida.append(x.windowTitle())
        if x.toolTip():
            salida.append(x.toolTip())
        if isinstance(x, (QLabel, QAbstractButton)) and x.text():
            salida.append(re.sub(r"<[^>]+>", " ", x.text()))
        elif isinstance(x, QComboBox):
            salida += [x.itemText(i) for i in range(x.count())]
    return salida


@pytest.mark.parametrize("deporte", OTROS)
def test_en_pantalla_no_queda_nada_del_karate(deporte, monkeypatch):
    from PySide6.QtWidgets import QApplication

    from karlos_core.utils.config_loader import load_config
    from karlos_core.views.bout_info_popup import BoutInfoPopup
    from karlos_core.views.main_window import MainWindow
    from karlos_core.views.referee_stop_popup import RefereeStopPopup
    QApplication.instance() or QApplication([])
    _con_su_edicion(deporte, monkeypatch)
    catalogo.establecer(deporte)
    cfg, meta = load_config(deporte)
    ventanas = [MainWindow(cfg, meta),
                BoutInfoPopup(cfg.athlete_a_label, cfg.athlete_b_label, sport_id=deporte),
                RefereeStopPopup("AKA", cfg.colors, list(cfg.referee_stop_types))]
    sueltos = sorted({m.group(0) for w in ventanas for t in _textos_visibles(w)
                      for m in _del_karate(t)})
    for w in ventanas:
        w.close()
    assert not sueltos


def _combate(deporte):
    from karlos_core.models.annotation import Annotation
    catalogo.establecer(deporte)
    puntua = next(p.codigo for p in catalogo.activo().reglamento.puntuaciones if p.puntos > 0)
    return [
        Annotation(athlete="AKA", category="ATTACK", subcategory="X", technique="T",
                   score=puntua, f_start=100, f_end=110),
        Annotation(athlete="AO", category="ATTACK", subcategory="X", technique="T",
                   score="", f_start=30 * (SPORTS[deporte]["rules"]["round_s"] + 10),
                   f_end=30 * (SPORTS[deporte]["rules"]["round_s"] + 10) + 10),
    ]


@pytest.mark.parametrize("deporte, a, b, area", [
    ("taekwondo", "chung", "hong", "court"),
    ("box", "red", "blue", "ring"),
    ("kickboxing", "red", "blue", "ring"),
])
def test_el_libro_habla_del_deporte_que_se_anota(deporte, a, b, area, monkeypatch):
    from karlos_core.tests import apoyo_libro as libro_combate
    _con_su_edicion(deporte, monkeypatch)
    datos = libro_combate.componer(
        _combate(deporte), fps=30.0, fight_start=0, fight_end=30 * 400,
        bout_info={"athlete_a_name": "Uno", "athlete_b_name": "Dos", "tatami": "2"})
    (combate,) = datos["bouts"]
    nombres = [c.etiqueta for c in catalogo.activo().competidores]
    assert [n.lower() for n in nombres] == [a, b]
    assert (combate["athlete_a_label"], combate["athlete_a_name"]) == (nombres[0], "Uno")
    assert (combate["athlete_b_label"], combate["athlete_b_name"]) == (nombres[1], "Dos")
    assert combate["area"] == "2"
    descripciones = {f["column"]: f["description"] for f in datos["dictionary"] if f["sheet"] == "bouts"}
    assert descripciones["area"].lower().startswith(area)
    eventos = {f["column"]: f["description"] for f in datos["dictionary"] if f["sheet"] == "events"}
    assert nombres[0] in eventos["points_a"] and nombres[1] in eventos["sanctions_b"]
    fases = [f["period"] for f in datos["events"]]
    assert fases[0] == "Round_1" and fases[1] == "Round_2"
    assert [f["athlete"] for f in datos["events"]] == nombres
    cabeceras = [f["column"] for f in datos["dictionary"]] + [f["description"] for f in datos["dictionary"]]
    assert not any(KARATE.search(l) for l in cabeceras)


def test_el_csv_de_un_deporte_se_vuelve_a_leer_igual(tmp_path):
    from karlos_core.tests import apoyo_libro as libro_combate
    ruta = tmp_path / "c.xlsx"
    libro_combate.escribir(ruta, _combate("taekwondo"), fps=30.0, fight_start=0, fight_end=30 * 400)
    _, anotaciones = libro_combate.leer(ruta)
    assert len(anotaciones) == 2
    for a in anotaciones:
        assert not any(k.startswith("q:") for k in a.sport_specific_data)
    assert [a.athlete for a in anotaciones] == ["AKA", "AO"]


def _ventana_del_taekwondo(datos=None):
    from PySide6.QtWidgets import QApplication

    from karlos_core.views.bout_info_popup import BoutInfoPopup
    QApplication.instance() or QApplication([])
    catalogo.establecer("taekwondo")
    return BoutInfoPopup("Chung", "Hong", existing_data=datos, sport_id="taekwondo")


def _opciones(ventana, clave):
    combo = ventana._combos[clave]
    return [combo.itemData(i) for i in range(combo.count()) if combo.itemData(i)]


def _elegir(ventana, clave, valor):
    combo = ventana._combos[clave]
    combo.setCurrentIndex(combo.findData(valor))


def test_la_edad_se_pregunta_antes_que_el_peso_y_lo_manda():
    v = _ventana_del_taekwondo()
    orden = list(v._combos)
    assert orden.index("age_category") < orden.index("weight_category")

    _elegir(v, "gender", "Male")
    _elegir(v, "age_category", "Cadet (12-14)")
    assert _opciones(v, "weight_category")[:2] == ["-33 kg", "-37 kg"]
    _elegir(v, "age_category", "Senior (17+)")
    assert _opciones(v, "weight_category")[:2] == ["-54 kg", "-58 kg"]
    _elegir(v, "gender", "Female")
    assert _opciones(v, "weight_category")[:2] == ["-46 kg", "-49 kg"]


def test_la_duracion_del_asalto_sigue_al_numero_de_asaltos():
    v = _ventana_del_taekwondo()
    _elegir(v, "num_rounds", "3")
    assert _opciones(v, "round_duration") == ["2 min", "1 min 30 s", "1 min"]
    _elegir(v, "num_rounds", "1")
    assert _opciones(v, "round_duration") == ["5 min"]


def test_al_reabrir_la_ventana_siguen_puestos_el_peso_y_la_duracion():
    v = _ventana_del_taekwondo({
        "gender": "Female", "age_category": "Junior (15-17)", "weight_category": "-52 kg",
        "num_rounds": "2", "round_duration": "2 min"})
    assert v._combos["weight_category"].currentData() == "-52 kg"
    assert v._combos["round_duration"].currentData() == "2 min"


def test_el_karate_guarda_su_peso_al_reabrir():
    from PySide6.QtWidgets import QApplication

    from karlos_core.views.bout_info_popup import BoutInfoPopup
    QApplication.instance() or QApplication([])
    catalogo.establecer("karate")
    v = BoutInfoPopup("AKA", "AO", sport_id="karate", existing_data={
        "category_type": "Kumite Male", "weight_category": "-67 kg"})
    assert v._combos["weight_category"].currentData() == "-67 kg"


def test_la_tactica_y_la_lateralidad_llegan_al_libro(tmp_path):
    from karlos_core.models.annotation import Annotation
    from karlos_core.utils.merge_utils import guardar_respuestas_extra, parse_combined_level
    from karlos_core.tests import apoyo_libro as libro_combate
    catalogo.establecer("taekwondo")
    respuestas = parse_combined_level(
        "Action: Simultaneous Counterattack | Stance: Rear Leg | Sidedness: Left | Target: Head")
    datos: dict = {}
    guardar_respuestas_extra(datos, respuestas)
    datos.update({"stance": respuestas["stance"], "target": respuestas["target"],
                  "action_type": respuestas["action"]})
    patada = Annotation(athlete="AKA", category="ATTACK", subcategory="CIRCULAR KICKS",
                        technique="Dollyeo-chagi", level="Head", score="3_PTS",
                        f_start=100, f_end=120, sport_specific_data=datos)
    ruta = tmp_path / "tkd.xlsx"
    libro_combate.escribir(ruta, [patada], fps=30.0, fight_start=0, fight_end=30 * 400)
    (fila,) = libro_combate.celdas(ruta)["events"]
    assert fila["context"] == "Simultaneous Counterattack"
    assert fila["q_sidedness"] == "Left"
    _, (leida,) = libro_combate.leer(ruta)
    assert leida.sport_specific_data.get("q:Sidedness") == "Left"


def test_la_ventana_de_edicion_corrige_con_la_tactica_del_deporte():
    from PySide6.QtWidgets import QApplication

    from karlos_core.models.annotation import Annotation
    from karlos_core.utils.config_loader import load_config
    from karlos_core.views.edit_annotation_popup import EditAnnotationPopup
    QApplication.instance() or QApplication([])
    catalogo.establecer("taekwondo")
    cfg, _ = load_config("taekwondo")
    patada = Annotation(athlete="AKA", category="ATTACK", subcategory="CIRCULAR KICKS",
                        technique="Dollyeo-chagi", level="Head", f_start=10, f_end=40,
                        sport_specific_data={"stance": "Rear Leg", "target": "Head"})
    v = EditAnnotationPopup(annotation=patada, config=cfg, colors=cfg.colors,
                            sport_id="taekwondo", fps=30.0)
    opciones = [v._context_combo.itemText(i) for i in range(v._context_combo.count())]
    assert "Simultaneous Counterattack" in opciones
    assert "Counter" not in opciones and "Combination" not in opciones
    assert v._contact_combo is not None
    catalogo.establecer("box")
    cfg_box, _ = load_config("box")
    golpe = Annotation(athlete="AKA", category="ATTACK", subcategory="PUNCHES",
                       technique="Jab", f_start=10, f_end=40)
    box = EditAnnotationPopup(annotation=golpe, config=cfg_box, colors=cfg_box.colors,
                              sport_id="box", fps=30.0)
    dictamenes = [box._contact_combo.itemText(i) for i in range(box._contact_combo.count())]
    assert dictamenes == ["", "Landed", "Blocked", "Missed"]
    tacticas = [box._context_combo.itemText(i) for i in range(box._context_combo.count())]
    assert tacticas == ["", "Attack", "Counterattack"]


def test_el_karate_sigue_corrigiendo_igual():
    from PySide6.QtWidgets import QApplication

    from karlos_core.models.annotation import Annotation
    from karlos_core.utils.config_loader import load_config
    from karlos_core.views.edit_annotation_popup import EditAnnotationPopup
    QApplication.instance() or QApplication([])
    catalogo.establecer("karate")
    cfg, _ = load_config("karate")
    puno = Annotation(athlete="AKA", category="ATTACK", subcategory="HAND TECHNIQUES",
                      technique="Gyaku Tsuki", level="Chudan", f_start=10, f_end=40,
                      sport_specific_data={"base_technique": "Tsuki", "stance": "Rear"})
    v = EditAnnotationPopup(annotation=puno, config=cfg, colors=cfg.colors,
                            sport_id="karate", fps=30.0)
    opciones = [v._context_combo.itemText(i) for i in range(v._context_combo.count())]
    assert opciones == ["", "Direct", "Counter", "Anticipation", "Combination"]
    assert v._contact_combo is not None


def test_la_zona_del_low_kick_tiene_su_columna(tmp_path):
    from karlos_core.models.annotation import Annotation
    from karlos_core.utils.merge_utils import guardar_respuestas_extra, parse_combined_level
    from karlos_core.tests import apoyo_libro as libro_combate
    catalogo.establecer("kickboxing")
    respuestas = parse_combined_level(
        "Action: Counter | Stance: Rear | Target: Legs | Leg Zone: Calf | Contact: Scored")
    datos: dict = {"stance": "Rear", "target": "Legs", "action_type": "Counter", "contact": "Scored"}
    guardar_respuestas_extra(datos, respuestas)
    patada = Annotation(athlete="AKA", category="ATTACK", subcategory="KICKS",
                        technique="Low Kick", level="Legs", score="SCORED",
                        f_start=100, f_end=110, round=2, sport_specific_data=datos)
    ruta = tmp_path / "k.xlsx"
    libro_combate.escribir(ruta, [patada], fps=30.0, fight_start=0, fight_end=30 * 400)
    datos = libro_combate.celdas(ruta)
    assert datos["bouts"][0]["sport"] == "kickboxing"
    (fila,) = datos["events"]
    assert fila["q_leg_zone"] == "Calf"
    assert fila["context"] == "Counter"
    _, (leida,) = libro_combate.leer(ruta)
    assert leida.sport_specific_data.get("q:Leg Zone") == "Calf"
    for clave, valor in (("stance", "Rear"), ("action_type", "Counter"), ("contact", "Scored")):
        assert leida.sport_specific_data.get(clave) == valor
    assert (leida.level, leida.score, leida.technique) == ("Legs", "SCORED", "Low Kick")


def test_la_ventana_de_edicion_del_kickboxing_tiene_dictamen_y_contexto():
    from PySide6.QtWidgets import QApplication

    from karlos_core.models.annotation import Annotation
    from karlos_core.utils.config_loader import load_config
    from karlos_core.views.edit_annotation_popup import EditAnnotationPopup
    QApplication.instance() or QApplication([])
    catalogo.establecer("kickboxing")
    cfg, _ = load_config("kickboxing")
    patada = Annotation(athlete="AKA", category="ATTACK", subcategory="KICKS",
                        technique="Low Kick", level="Legs", score="SCORED", f_start=10, f_end=40,
                        sport_specific_data={"stance": "Rear", "target": "Legs",
                                             "action_type": "Counter", "contact": "Scored",
                                             "q:Leg Zone": "Calf"})
    v = EditAnnotationPopup(annotation=patada, config=cfg, colors=cfg.colors,
                            sport_id="kickboxing", fps=30.0)
    dictamenes = [v._contact_combo.itemText(i) for i in range(v._contact_combo.count())]
    assert dictamenes == ["", "Scored", "Blocked", "Missed", "Foul"]
    assert v._context_combo.currentText() == "Counter"
    assert set(v._dim_combos) >= {"Stance", "Leg Zone"}
    assert v._dim_combos["Stance"].currentText() == "Rear"
    assert v._dim_combos["Leg Zone"].currentText() == "Calf"
    v._on_save()
    assert v.edited.sport_specific_data == patada.sport_specific_data
    assert (v.edited.level, v.edited.score) == ("Legs", "SCORED")
