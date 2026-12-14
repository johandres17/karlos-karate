from __future__ import annotations

import json
import random

import pytest

from karlos_libre import generador
from karlos_libre import protocolo as pr
from karlos_libre.arbol import ArbolLibre


def _claves(p, *rechazos):
    return {r.clave for r in pr.validar(p)} >= set(rechazos)


def test_el_ejemplo_es_valido_y_su_huella_es_estable():
    p = pr.ejemplo()
    assert pr.validar(p) == []
    assert p["fingerprint"] == pr.huella(p) == pr.huella(json.loads(pr.a_json(p)))
    assert len(p["fingerprint"]) == 64


def test_la_huella_es_funcion_pura_del_contenido_de_datos():
    p = pr.ejemplo()
    renombrado = dict(p, name="Otro nome", version=7, id="otro")
    assert pr.huella(renombrado) == pr.huella(p)
    cambiado = json.loads(json.dumps(p))
    cambiado["levels"][1]["options"][0]["label"] = "Esquerda"
    assert pr.huella(cambiado) != pr.huella(p)
    puntos = json.loads(json.dumps(p))
    puntos["points"]["values"]["scored"] = 2
    assert pr.huella(puntos) != pr.huella(p)
    estados = json.loads(json.dumps(p))
    estados["states"]["fighting"] = "luta"
    assert pr.huella(estados) != pr.huella(p)


def test_la_huella_no_depende_del_orden_de_las_claves_ni_de_espacios():
    p = pr.ejemplo()
    desordenado = json.loads(json.dumps(p, sort_keys=True))
    desordenado["levels"][0]["question"] = "  Action "
    assert pr.huella(desordenado) == pr.huella(p)


def test_de_json_rechaza_una_huella_que_no_cuadra():
    p = pr.ejemplo()
    p["fingerprint"] = "0" * 64
    with pytest.raises(ValueError):
        pr.de_json(json.dumps(p))
    with pytest.raises(ValueError):
        pr.de_json(json.dumps({"format": 2}))


def test_la_validacion_dice_por_que():
    p = pr.ejemplo()
    p["name"] = " "
    assert _claves(p, "studio.err_nombre")
    p = pr.ejemplo()
    p["levels"][1]["options"] = []
    assert _claves(p, "studio.err_sin_opciones")
    p = pr.ejemplo()
    p["levels"][1]["options"][1]["label"] = "left"
    assert _claves(p, "studio.err_repetida")
    p = pr.ejemplo()
    p["levels"][1]["when"] = {"level": "result", "options": ["scored"]}
    assert _claves(p, "studio.err_condicion")
    p = pr.ejemplo()
    p["levels"][1]["when"] = {"level": "nada", "options": ["x"]}
    assert _claves(p, "studio.err_condicion")
    p = pr.ejemplo()
    p["levels"][1]["options"] = [{"id": f"o{i}", "label": f"O{i}"} for i in range(11)]
    assert _claves(p, "studio.err_demasiadas")
    p = pr.ejemplo()
    p["levels"][0]["options"] = [{"id": f"o{i}", "label": f"O{i}", "role": "attack"} for i in range(8)]
    assert _claves(p, "studio.err_demasiadas")
    p = pr.ejemplo()
    p["levels"][0]["options"][0]["label"] = "Unidentifiable"
    assert _claves(p, "studio.err_reservado")
    p = pr.ejemplo()
    p["competitors"] = ["Red", "red"]
    assert _claves(p, "studio.err_competidores_iguales")
    p = pr.ejemplo()
    p["points"]["values"]["scored"] = -1
    assert _claves(p, "studio.err_puntos")
    p = pr.ejemplo()
    p["levels"] = [dict(p["levels"][1], id=f"n{i}") for i in range(13)]
    assert _claves(p, "studio.err_demasiados_niveles")


def test_toda_clave_de_rechazo_tiene_texto():
    from karlos_core.utils.i18n import I18n
    import inspect
    fuente = inspect.getsource(pr.validar)
    claves = {parte.split('"')[0] for parte in fuente.split('Rechazo("')[1:]}
    assert len(claves) >= 20
    for clave in claves:
        assert I18n().t(clave) != clave


def test_fijar_ids_da_ids_legibles_y_arrastra_condiciones_y_puntos():
    p = pr.nuevo("Meu protocolo")
    p["levels"] = [
        {"id": "_1", "question": "Ação", "options": [
            {"id": "_2", "label": "Ataque", "role": "attack"},
            {"id": "_3", "label": "Defesa", "role": "defence"}]},
        {"id": "_4", "question": "Resultado", "when": {"level": "_1", "options": ["_2"]},
         "options": [{"id": "_5", "label": "Ponto"}, {"id": "_6", "label": "Nada"}]},
    ]
    p["points"] = {"level": "_4", "values": {"_5": 1, "_6": 0}}
    fijo = pr.fijar_ids(p)
    assert fijo["id"].startswith("meu_protocolo-")
    assert [n["id"] for n in fijo["levels"]] == ["acao", "resultado"]
    assert fijo["levels"][1]["when"] == {"level": "acao", "options": ["ataque"]}
    assert fijo["points"] == {"level": "resultado", "values": {"ponto": 1, "nada": 0}}
    assert pr.validar(fijo) == []


def _aleatorio(rng: random.Random) -> dict:
    p = pr.nuevo(f"P{rng.randint(0, 999)}")
    p["id"] = f"p{rng.randint(0, 10 ** 6)}"
    p["stops"] = rng.sample(["Break", "Stop", "Time"], rng.randint(0, 3))
    niveles = []
    for i in range(rng.randint(1, pr.MAX_NIVELES)):
        tope = pr.max_opciones(p, i)
        opciones = []
        for j in range(rng.randint(1, tope)):
            o = {"id": f"o{j}", "label": f"N{i}O{j}"}
            if i == 0:
                o["role"] = rng.choice(pr.PAPELES)
            opciones.append(o)
        nivel = {"id": f"n{i}", "question": f"Q{i}", "options": opciones}
        if i > 0 and rng.random() < 0.5:
            origen = niveles[rng.randrange(i)]
            elegidas = rng.sample([o["id"] for o in origen["options"]],
                                  rng.randint(1, len(origen["options"])))
            nivel["when"] = {"level": origen["id"], "options": elegidas}
        niveles.append(nivel)
    p["levels"] = niveles
    if rng.random() < 0.7:
        nivel = rng.choice(niveles)
        p["points"] = {"level": nivel["id"],
                       "values": {o["id"]: rng.randint(0, 3) for o in nivel["options"]}}
    return pr.con_huella(p)


def _caminos(p):
    pendientes = [ArbolLibre(p)]
    terminados = 0
    while pendientes:
        a = pendientes.pop()
        paso = a.paso_actual()
        if paso is None:
            if a.descartada:
                continue
            assert a.completa
            tecnica, nivel, categoria, _grupo = a.resultado()
            assert tecnica and categoria
            for parte in filter(None, [] if a.no_identificable else nivel.split(" | ")):
                ident, _, valor = parte.partition(": ")
                assert pr.nivel_de(p, ident) is not None and valor
            terminados += 1
            if terminados > 400:
                return terminados
            continue
        assert len(paso.opciones) <= pr.MAX_OPCIONES
        for _etiqueta, clave in paso.opciones:
            b = a.copiar()
            b.elegir(clave)
            pendientes.append(b)
    return terminados


@pytest.mark.parametrize("semilla", range(25))
def test_protocolos_al_azar_validos_viajan_y_se_recorren(semilla):
    rng = random.Random(semilla)
    p = _aleatorio(rng)
    assert pr.validar(p) == []
    assert pr.de_json(pr.a_json(p)) == p
    assert _caminos(p) > 0
    config = generador.configuracion(p)
    from karlos_core.utils.config_loader import load_config_from_dict
    taxonomia, meta = load_config_from_dict(config)
    nombres = {t["name"] for g in config["taxonomy"] for t in g["techniques"]}
    assert {o["label"] for o in p["levels"][0]["options"]} <= nombres
    assert config["rules"]["rounds"] == p["rounds"]["count"]
    assert (config["sport"]["athlete_a_label"], config["sport"]["athlete_b_label"]) == tuple(
        p["competitors"])
