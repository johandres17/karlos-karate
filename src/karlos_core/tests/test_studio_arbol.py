from __future__ import annotations

import pytest

from karlos_core import catalogo
from karlos_core.deporte import huella_de, protocolo_de
from karlos_core.utils.i18n import I18n
from karlos_libre import protocolo as pr
from karlos_libre.arbol import ArbolLibre
from karlos_libre.studio import STUDIO


@pytest.fixture(autouse=True)
def libre():
    estado = catalogo.CATALOGO.estado()
    STUDIO.activar(pr.ejemplo())
    catalogo.establecer("custom")
    yield
    catalogo.CATALOGO.reponer(estado)


def recorrer(*claves) -> ArbolLibre:
    a = catalogo.activo().arbol()
    for clave in claves:
        a.elegir(clave)
    return a


def test_el_paquete_sale_del_protocolo():
    pack = catalogo.activo()
    assert pack.id == "custom"
    assert huella_de(pack) == pr.ejemplo()["fingerprint"]
    assert protocolo_de(pack)["name"] == "Example protocol"
    assert pack.reglamento.asaltos == 3
    assert catalogo.etiqueta("AKA") == "Red" and catalogo.etiqueta("AO") == "Blue"
    assert pack.reglamento.puntos("Scored") == 1 and pack.reglamento.puntos("Not scored") == 0
    assert [e["name"] for e in pack.configuracion()["referee_stop_types"]] == ["Break"]


def test_la_primera_pregunta_trae_las_fijas():
    paso = recorrer().paso_actual()
    claves = [k for _e, k in paso.opciones]
    assert claves == ["action=attack", "action=defence", "action=feint", "parada", "descartar",
                      "no_ident"]
    etiquetas = [e for e, _k in paso.opciones]
    assert I18n().t("studio.no_ident") in etiquetas and I18n().t("studio.descartar") in etiquetas


def test_la_condicion_pregunta_el_resultado_solo_tras_un_ataque():
    ataque = recorrer("action=attack", "side=left")
    assert ataque.paso_actual().pregunta == "Result"
    ataque.elegir("result=scored")
    assert ataque.completa
    assert ataque.resultado() == ("Attack", "side: Left | result: Scored", "ATTACK", "ATTACK")
    assert ataque.codigo_de_puntuacion == "Scored"
    defensa = recorrer("action=defence", "side=right")
    assert defensa.completa and defensa.paso_actual() is None
    assert defensa.resultado() == ("Defence", "side: Right", "DEFENSE", "DEFENSE")
    assert defensa.codigo_de_puntuacion is None
    finta = recorrer("action=feint", "side=left")
    assert finta.resultado()[2] == "TACTICS"


def test_retroceder_deshace_hasta_el_principio():
    a = recorrer("action=attack", "side=left", "result=scored")
    while a.retroceder():
        pass
    assert a.elegidas == {} and a.paso_actual().pregunta == "Action"


def test_parada_y_no_identificable():
    parada = recorrer("parada", "P:Break")
    assert parada.completa and parada.resultado() == ("Break", "", "REFEREE STOP", "REFEREE")
    assert parada.tipo_de_parada == "Break"
    nada = recorrer("no_ident")
    assert not nada.completa and nada.paso_actual() is not None
    nada.elegir("Mot:Other")
    assert nada.completa and nada.pide_motivo_escrito
    assert recorrer("descartar").descartada


def test_profundidad_cuenta_las_preguntas_posibles():
    assert recorrer().profundidad() == (1, 3)
    assert recorrer("action=defence").profundidad() == (2, 2)
    assert recorrer("action=attack", "side=left").profundidad() == (3, 3)


def test_el_informe_tiene_una_tabla_por_pregunta():
    from types import SimpleNamespace

    from karlos_core import informe_tecnico
    filas = [SimpleNamespace(athlete="AKA", category="ATTACK", technique="Attack", level="",
                             score="Scored", round=1, notes="",
                             sport_specific_data={"q:side": "Left", "q:result": "Scored"}),
             SimpleNamespace(athlete="AO", category="DEFENSE", technique="Defence", level="",
                             score="NONE", round=1, notes="",
                             sport_specific_data={"q:side": "Right"})]
    r = informe_tecnico.resumen(filas, False, catalogo.activo().reglamento.puntos)
    titulos = [t for t, _f in informe_tecnico._tablas(r)]
    assert "Side" in titulos and "Result" in titulos
    lado = dict(informe_tecnico._tablas(r))["Side"]
    assert dict(lado) == {"Left": [1, 0], "Right": [0, 1]}
