from __future__ import annotations

import json

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from karlos_core.utils.i18n import I18n
from karlos_libre import almacen
from karlos_libre import protocolo as pr


@pytest.fixture(autouse=True)
def carpeta(tmp_path, monkeypatch):
    destino = tmp_path / "protocols"
    destino.mkdir()
    monkeypatch.setattr(almacen, "carpeta", lambda: destino)
    return destino


def _propio(nombre="Judo de teste"):
    p = pr.ejemplo()
    p["id"] = ""
    p["name"] = nombre
    return p


def test_guardar_da_id_y_archivo(carpeta):
    p = almacen.guardar(_propio())
    assert p["id"].startswith("judo_de_teste-") and p["version"] == 1
    assert [r.name for r in carpeta.glob("*.json")] == [f"{p['id']}-v1.json"]
    assert almacen.listar() == [p]


def test_una_version_usada_no_se_sobrescribe(carpeta):
    p = almacen.guardar(_propio())
    cambio = json.loads(json.dumps(p))
    cambio["stops"] = ["Matte"]
    sin_usar = almacen.guardar(cambio)
    assert sin_usar["version"] == 1 and len(list(carpeta.glob("*.json"))) == 1
    almacen.marcar_usado(sin_usar)
    otra = json.loads(json.dumps(sin_usar))
    otra["stops"] = ["Matte", "Sono-mama"]
    nueva = almacen.guardar(otra)
    assert nueva["version"] == 2
    assert [v["version"] for v in almacen.versiones(p["id"])] == [1, 2]
    assert almacen.versiones(p["id"])[0]["stops"] == ["Matte"]
    assert almacen.listar() == [nueva]
    assert almacen.guardar(nueva) == nueva


def test_no_se_guarda_lo_invalido():
    p = _propio("")
    with pytest.raises(ValueError):
        almacen.guardar(p)


def test_duplicar_borrar_exportar_importar_buscar(carpeta, tmp_path):
    p = almacen.guardar(_propio())
    copia = almacen.duplicar(p, "Cópia")
    assert copia["id"] != p["id"] and copia["fingerprint"] == p["fingerprint"]
    fuera = almacen.exportar(p, tmp_path / "fora.json")
    assert almacen.borrar(p["id"]) == 1
    assert (carpeta / "deleted").is_dir()
    assert [x["id"] for x in almacen.listar()] == [copia["id"]]
    vuelto = almacen.importar(fuera)
    assert vuelto["id"] == p["id"] and vuelto["fingerprint"] == p["fingerprint"]
    assert almacen.buscar(p["fingerprint"]) is not None
    assert almacen.buscar("f" * 64) is None


def test_buscar_en_la_carpeta_de_un_csv(tmp_path):
    otra = tmp_path / "junto_ao_csv"
    otra.mkdir()
    ajeno = _propio("Alheio")
    ajeno["stops"] = ["Hajime"]
    ajeno = pr.con_huella(pr.fijar_ids(ajeno))
    (otra / "combate.protocol.json").write_text(pr.a_json(ajeno), encoding="utf-8")
    assert almacen.buscar(ajeno["fingerprint"]) is None
    assert almacen.buscar(ajeno["fingerprint"], [otra])["name"] == "Alheio"


def test_un_archivo_roto_no_se_lista(carpeta):
    (carpeta / "roto.json").write_text("{", encoding="utf-8")
    p = pr.ejemplo()
    p["fingerprint"] = "0" * 64
    (carpeta / "falso.json").write_text(json.dumps(p), encoding="utf-8")
    assert almacen.listar() == []


@pytest.fixture()
def editor(monkeypatch):
    from karlos_libre.vistas import EditorProtocolo
    monkeypatch.setattr(QMessageBox, "question",
                        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))
    e = EditorProtocolo(_propio())
    e.show()
    QApplication.processEvents()
    yield e
    e.close()


def test_el_editor_deshace_y_rehace(editor):
    original = editor.protocolo["name"]
    editor._nombre.setFocus()
    editor._nombre.selectAll()
    QTest.keyClicks(editor._nombre, "Karate livre")
    assert editor.protocolo["name"] == "Karate livre"
    editor._nuevo_nivel()
    assert len(editor.protocolo["levels"]) == 4
    editor.deshacer()
    assert len(editor.protocolo["levels"]) == 3
    editor.deshacer()
    assert editor.protocolo["name"] == original
    editor.rehacer()
    editor.rehacer()
    assert editor.protocolo["name"] == "Karate livre" and len(editor.protocolo["levels"]) == 4


def test_el_editor_no_guarda_lo_invalido_y_dice_por_que(editor):
    editor._nombre.setFocus()
    editor._nombre.selectAll()
    QTest.keyClick(editor._nombre, Qt.Key_Delete)
    assert editor.protocolo["name"] == ""
    assert not editor._guardar.isEnabled()
    assert editor._aviso.text() == I18n().t("studio.err_nombre")
    editor.deshacer()
    assert editor._guardar.isEnabled()


def test_el_editor_guarda_y_la_vista_previa_es_el_panel_real(editor):
    from karlos_core.views.guided_panel import GuidedPanel
    assert isinstance(editor.panel, GuidedPanel)
    editor._elegir_nivel(2)
    editor._nueva_opcion()
    fila = editor._tabla.rowCount() - 1
    editor._tabla.item(fila, 0).setText("Anulado")
    assert [o["label"] for o in editor.protocolo["levels"][2]["options"]][-1] == "Anulado"
    editor._guardar_y_cerrar()
    assert editor.guardado is not None
    assert [o["id"] for o in editor.guardado["levels"][2]["options"]][-1] == "anulado"
    assert almacen.listar()[0]["fingerprint"] == editor.guardado["fingerprint"]


def test_la_lista_usa_el_elegido(monkeypatch):
    from karlos_libre.vistas import DialogoProtocolos
    guardado = almacen.guardar(_propio())
    d = DialogoProtocolos()
    d.show()
    QApplication.processEvents()
    assert d._lista.count() == 1 and d._usar_b.isEnabled()
    monkeypatch.setattr(QMessageBox, "question",
                        staticmethod(lambda *a, **k: QMessageBox.StandardButton.No))
    d._borrar()
    assert d._lista.count() == 1
    QTest.keyClick(d, Qt.Key_Return)
    assert d.elegido["fingerprint"] == guardado["fingerprint"]
