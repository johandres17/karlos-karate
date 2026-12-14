from __future__ import annotations

import json
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings

from karlos_core import identidad
from karlos_ediciones import karlos


@pytest.fixture()
def casa(tmp_path, monkeypatch, request):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    nombre = request.node.name.replace("[", "_").replace("]", "")
    edicion = identidad.Edicion(
        nombre="Karlos", version="1.0.0", identificador="x", ajustes=("Karlitos", f"N_{nombre}"),
        carpeta=tmp_path / ".karlos", deportes=(),
        ajustes_anteriores=("Karlitos", f"V_{nombre}"), carpeta_anterior=tmp_path / ".karlos_karate")
    for par in (edicion.ajustes, edicion.ajustes_anteriores):
        QSettings(*par).clear()
    return tmp_path, edicion


def _viejos(edicion, carpeta: Path):
    viejos = QSettings(*edicion.ajustes_anteriores)
    viejos.setValue("i18n/language", "es")
    viejos.setValue("evaluador/nombre", "observador 1")
    viejos.sync()
    (carpeta / ".karlos_karate").mkdir()
    rondas = {"rounds": [{"evaluator_id": "e1", "occasion": 2, "label": "Pass 2"}],
              "active_round_index": 0}
    (carpeta / ".karlos_karate" / "rounds.json").write_text(json.dumps(rondas), encoding="utf-8")
    return rondas


def test_la_edicion_hereda_de_karlos_karate():
    assert karlos.EDICION.ajustes_anteriores == ("Karlitos", "KarlosKarate")
    assert karlos.EDICION.carpeta_anterior == Path.home() / ".karlos_karate"
    assert karlos.EDICION.ajustes != karlos.EDICION.ajustes_anteriores


def test_la_primera_vez_copia_los_ajustes_y_las_pasadas(casa):
    carpeta, edicion = casa
    rondas = _viejos(edicion, carpeta)
    viejo = (carpeta / ".karlos_karate" / "rounds.json").read_bytes()
    identidad.heredar(edicion)
    nuevos = QSettings(*edicion.ajustes)
    assert nuevos.value("i18n/language") == "es"
    assert nuevos.value("evaluador/nombre") == "observador 1"
    assert json.loads((carpeta / ".karlos" / "rounds.json").read_text(encoding="utf-8")) == rondas
    viejos = QSettings(*edicion.ajustes_anteriores)
    assert sorted(viejos.allKeys()) == ["evaluador/nombre", "i18n/language"]
    assert (carpeta / ".karlos_karate" / "rounds.json").read_bytes() == viejo


def test_la_segunda_vez_no_pisa_lo_cambiado(casa):
    carpeta, edicion = casa
    _viejos(edicion, carpeta)
    identidad.heredar(edicion)
    nuevos = QSettings(*edicion.ajustes)
    nuevos.setValue("i18n/language", "ja")
    nuevos.sync()
    propias = '{"rounds": [], "active_round_index": -1}'
    (carpeta / ".karlos" / "rounds.json").write_text(propias, encoding="utf-8")
    identidad.heredar(edicion)
    assert QSettings(*edicion.ajustes).value("i18n/language") == "ja"
    assert (carpeta / ".karlos" / "rounds.json").read_text(encoding="utf-8") == propias


def test_sin_karlos_karate_no_hace_nada(casa):
    carpeta, edicion = casa
    identidad.heredar(edicion)
    assert QSettings(*edicion.ajustes).allKeys() == []
    assert not (carpeta / ".karlos").exists()


def test_si_ya_hay_ajustes_propios_no_copia(casa):
    carpeta, edicion = casa
    _viejos(edicion, carpeta)
    propios = QSettings(*edicion.ajustes)
    propios.setValue("i18n/language", "fr")
    propios.sync()
    identidad.heredar(edicion)
    assert QSettings(*edicion.ajustes).allKeys() == ["i18n/language"]
    assert QSettings(*edicion.ajustes).value("i18n/language") == "fr"
