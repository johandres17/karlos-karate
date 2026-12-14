from __future__ import annotations

import json
import unicodedata
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QFileDialog, QMessageBox

from karlos_core import catalogo
from karlos_core.deporte import huella_de
from karlos_libre import almacen
from karlos_libre import protocolo as pr
from karlos_libre.studio import STUDIO

EJEMPLOS = Path(__file__).resolve().parents[3] / "examples"


@pytest.fixture(autouse=True)
def carpeta(tmp_path, monkeypatch):
    destino = tmp_path / "protocols"
    destino.mkdir()
    monkeypatch.setattr(almacen, "carpeta", lambda: destino)
    estado = catalogo.CATALOGO.estado()
    yield destino
    catalogo.CATALOGO.reponer(estado)


def _con_studio(p=None):
    STUDIO.activar(p or pr.ejemplo())
    catalogo.establecer("custom")


def _propio(nombre="Judo de teste"):
    p = pr.ejemplo()
    p["id"] = ""
    p["name"] = nombre
    return p


def _filas():
    from karlos_core.models.annotation import Annotation
    return [
        Annotation(athlete="AKA", category="ATTACK", subcategory="", technique="Attack", score="Scored",
                   f_start=100, f_end=120, round=1,
                   sport_specific_data={"q:side": "Left", "q:result": "Scored"}),
        Annotation(athlete="AO", category="DEFENSE", subcategory="", technique="Defence", score="NONE",
                   f_start=130, f_end=140, round=1, sport_specific_data={"q:side": "Right"}),
    ]


class _Tabla:
    def __init__(self, registros):
        self.records = list(registros)
        self.limpiada = False

    def clear_all(self):
        self.limpiada = True
        self.records = []

    def add_annotation(self, a):
        self.records.append(a)


def test_con_studio_un_libro_sin_huella_no_se_carga_y_la_tabla_no_cambia(tmp_path, monkeypatch):
    from karlos_core.controllers.anotador.exportacion import ExportacionMixin
    from karlos_core.utils.i18n import I18n
    catalogo.establecer("karate")
    csv_karate = catalogo.activo().salidas().libro_del_combate()
    from karlos_core.models.annotation import Annotation
    ruta = tmp_path / "karate.xlsx"
    csv_karate.escribir(ruta, [Annotation(athlete="AKA", category="ATTACK", subcategory="HAND TECHNIQUES",
                                          technique="Gyaku Tsuki", level="Chudan", score="YUKO",
                                          f_start=100, f_end=120)], video="combate.mp4", fps=30.0)
    from openpyxl import load_workbook
    wb = load_workbook(ruta)
    for fila in wb["about"].iter_rows(min_row=2):
        if fila[0].value == "sport":
            fila[1].value = None
    wb.save(ruta)
    _con_studio()
    libro_combate = catalogo.activo().salidas().libro_del_combate()
    with pytest.raises(ValueError) as error:
        libro_combate.leer(ruta)
    assert not isinstance(error.value, libro_combate.OtroProtocolo)
    assert "Example protocol v1" in str(error.value)
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a: avisos.append(a[2])))
    previas = _filas()
    tabla = _Tabla(previas)
    yo = SimpleNamespace(window=SimpleNamespace(table_view=tabla), _i18n=I18n(),
                         _libro_de_otro_protocolo=lambda *a: avisos.append("otro"))
    ExportacionMixin._cargar_libro_combate(yo, str(ruta))
    assert len(avisos) == 1 and "karate.xlsx" in avisos[0]
    assert not tabla.limpiada and tabla.records == previas


def test_con_studio_un_libro_de_otro_deporte_dice_de_que_deporte_es(tmp_path):
    from karlos_core.models.annotation import Annotation
    from karlos_core.utils.i18n import I18n
    catalogo.establecer("karate")
    ruta = tmp_path / "karate.xlsx"
    catalogo.activo().salidas().libro_del_combate().escribir(
        ruta, [Annotation(athlete="AKA", category="ATTACK", subcategory="HAND TECHNIQUES",
                          technique="Gyaku Tsuki", level="Chudan", score="YUKO", f_start=100, f_end=120)],
        video="combate.mp4", fps=30.0)
    from karlos_core.tests.apoyo_libro import celdas
    assert {f["property"]: f["value"] for f in celdas(ruta)["about"]}["sport"] == "karate"
    nombre = catalogo.activo().nombre
    _con_studio()
    libro_combate = catalogo.activo().salidas().libro_del_combate()
    with pytest.raises(ValueError) as error:
        libro_combate.leer(ruta)
    assert not isinstance(error.value, libro_combate.OtroProtocolo)
    assert str(error.value) == I18n().t("libro.otro_deporte", nome="karate.xlsx", deporte=nombre,
                                        activo=catalogo.activo().nombre)


def test_un_deporte_de_fabrica_sigue_cargando_libros_sin_huella(tmp_path):
    catalogo.establecer("kickboxing")
    libro_combate = catalogo.activo().salidas().libro_del_combate()
    from karlos_core.models.annotation import Annotation
    ruta = tmp_path / "kb.xlsx"
    libro_combate.escribir(ruta, [Annotation(athlete="AKA", category="ATTACK", subcategory="PUNCHES",
                                           technique="Jab", f_start=10, f_end=20)],
                         video="kb.mp4", fps=30.0)
    from karlos_core.tests.apoyo_libro import celdas
    datos = celdas(ruta)
    assert {f["property"]: f["value"] for f in datos["about"]}["protocol_hash"] is None and not datos["protocol"]
    assert len(libro_combate.leer(ruta)[1]) == 1


def _hoja(destino):
    from openpyxl import load_workbook
    hoja = load_workbook(destino)["events"]
    filas = list(hoja.iter_rows(values_only=True))
    return list(filas[0]), [dict(zip(filas[0], f)) for f in filas[1:]]


def _conjunto(tmp_path, monkeypatch, deporte, registros):
    from karlos_core.controllers.anotador.exportacion import ExportacionMixin
    from karlos_core.models.state import FightSession
    from karlos_core.utils.i18n import I18n
    salida = tmp_path / f"conjunto_{deporte}"
    salida.mkdir()
    sesiones = [FightSession(id=0, video_path="/v/A.mp4", video_name="A.mp4", fps=30.0,
                             status="Completed", bout_metadata={}, annotations=registros)]
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a: str(salida)))
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a: QMessageBox.Ok))
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a: None))
    yo = SimpleNamespace(
        sessions=sesiones, window=SimpleNamespace(set_status_message=lambda *a: None),
        session_manager=SimpleNamespace(load_session=lambda v: {"evaluator_id": "e", "occasion": 1}),
        export_manager=catalogo.activo().salidas().exportador(), _sport_meta={"id": deporte},
        _i18n=I18n())
    ExportacionMixin._on_export_unified_dataset(yo)
    return _hoja(next(salida.glob("KarlosDataset_*.xlsx")))


def test_la_hoja_y_el_conjunto_de_studio_traen_todas_las_preguntas(tmp_path, monkeypatch):
    from karlos_salidas.export_manager import ExportManager
    _con_studio()
    em = ExportManager()
    em.set_records(_filas())
    em.set_sport_id("custom")
    destino = tmp_path / "combate.xlsx"
    em.export_xlsx(destino, force=True)
    columnas, filas = _hoja(destino)
    assert columnas[-2:] == ["q_side", "q_result"]
    assert [(f["q_side"], f["q_result"]) for f in filas] == [
        ("Left", "Scored"), ("Right", None)]
    nombres, filas_conjunto = _conjunto(tmp_path, monkeypatch, "custom", _filas())
    assert nombres == columnas
    assert [(f["q_side"], f["q_result"]) for f in filas_conjunto] == [
        ("Left", "Scored"), ("Right", None)]
    from karlos_core.tests.apoyo_libro import celdas
    huella = pr.ejemplo()["fingerprint"]
    about = {f["property"]: f["value"] for f in celdas(next((tmp_path / "conjunto_custom").glob("*.xlsx")))["about"]}
    assert (about["protocol_name"], about["protocol_version"], about["protocol_hash"]) == (
        "Example protocol", "1", huella)


@pytest.mark.parametrize("deporte", ["taekwondo", "box", "kickboxing"])
def test_las_columnas_de_los_deportes_de_fabrica_no_cambian(deporte, tmp_path, monkeypatch):
    from karlos_core.models.annotation import Annotation
    catalogo.establecer(deporte)
    em = catalogo.activo().salidas().exportador()
    registros = [Annotation(athlete="AKA", category="ATTACK", subcategory="", technique="X",
                            f_start=10, f_end=20,
                            sport_specific_data={"ring_zone": "Centre", "q:Leg Zone": "Calf"}),
                 Annotation(athlete="AO", category="ATTACK", subcategory="", technique="Y",
                            f_start=30, f_end=40)]
    em.set_records(list(registros))
    em.set_sport_id(deporte)
    destino = tmp_path / "f.xlsx"
    em.export_xlsx(destino, force=True)
    from karlos_salidas.esquema_libro import BASE, campos_del_paquete, identificador
    fijas = [c.nombre for c in BASE["events"]]
    propias = [("q_" + identificador(k[2:])) if k.startswith("q:") else identificador(k)
               for k in campos_del_paquete(catalogo.activo())]
    heredadas = ["ring_zone"] + ([] if "q:Leg Zone" in campos_del_paquete(catalogo.activo()) else ["q_leg_zone"])
    columnas, filas_hoja = _hoja(destino)
    assert columnas == fijas + propias + sorted(heredadas, key=lambda c: {"ring_zone": "ring_zone", "q_leg_zone": "q:Leg Zone"}[c])
    assert filas_hoja[0]["ring_zone"] == "Centre" and filas_hoja[0]["q_leg_zone"] == "Calf"
    em.set_records([registros[1]])
    em.export_xlsx(destino, force=True)
    assert _hoja(destino)[0] == fijas + propias
    nombres, _f = _conjunto(tmp_path, monkeypatch, deporte, registros)
    assert nombres == columnas


def test_guardar_sobre_la_version_abierta_crea_otra_y_no_toca_el_archivo(carpeta):
    p = almacen.guardar(_propio())
    archivo = carpeta / f"{p['id']}-v1.json"
    antes = archivo.read_bytes()
    _con_studio(p)
    assert almacen.cargada(p) and almacen.protegida(p) and not almacen.esta_usado(p)
    cambio = json.loads(json.dumps(p))
    cambio["stops"] = ["Matte"]
    nueva = almacen.guardar(cambio)
    assert nueva["version"] == 2 and nueva["id"] == p["id"]
    assert archivo.read_bytes() == antes
    assert huella_de(catalogo.activo()) == p["fingerprint"]


def test_un_guardado_sin_filas_marca_la_version_como_usada(tmp_path):
    from karlos_core.controllers.session_manager import SessionManager
    p = almacen.guardar(_propio())
    _con_studio(p)
    assert not almacen.esta_usado(p)
    SessionManager().save_session(str(tmp_path / "vacio.mp4"), {}, None, None, [])
    assert almacen.esta_usado(p)


def test_importar_una_version_borrada_con_otra_huella_da_id_nuevo(carpeta, tmp_path):
    p = almacen.guardar(_propio())
    assert almacen.borrar(p["id"]) == 1
    otra = json.loads(json.dumps(p))
    otra["stops"] = ["Matte"]
    otra.pop("fingerprint")
    fuera = tmp_path / "otra.json"
    fuera.write_text(json.dumps(otra), encoding="utf-8")
    importado = almacen.importar(fuera)
    assert importado["id"] != p["id"] and importado["fingerprint"] != p["fingerprint"]
    igual = tmp_path / "igual.json"
    igual.write_text(pr.a_json(p), encoding="utf-8")
    vuelto = almacen.importar(igual)
    assert (vuelto["id"], vuelto["version"], vuelto["fingerprint"]) == (
        p["id"], 1, p["fingerprint"])


def test_importar_una_version_usada_sin_archivo_da_id_nuevo(carpeta, tmp_path):
    p = pr.con_huella(dict(pr.ejemplo(), id="judo-lab"))
    almacen.marcar_usado(p)
    fuera = tmp_path / "p.json"
    fuera.write_text(pr.a_json(p), encoding="utf-8")
    assert almacen.importar(fuera)["id"] != "judo-lab"


def test_buscar_encuentra_una_huella_que_solo_esta_en_la_papelera():
    p = almacen.guardar(_propio())
    almacen.borrar(p["id"])
    assert almacen.listar() == []
    assert almacen.buscar(p["fingerprint"]) == p


def test_las_marcas_de_uso_no_se_pisan_y_no_hay_used_json(carpeta):
    a = almacen.guardar(_propio("A"))
    b = almacen.guardar(_propio("B"))
    almacen.marcar_usado(a)
    almacen.marcar_usado(b)
    almacen.marcar_usado(b)
    assert almacen.esta_usado(a) and almacen.esta_usado(b)
    (carpeta / f"{a['id']}-v1.used").unlink()
    assert not almacen.esta_usado(a) and almacen.esta_usado(b)
    assert not (carpeta / ".used.json").exists()
    assert sorted(r.name for r in carpeta.glob("*.used")) == [f"{b['id']}-v1.used"]


def test_marcar_usado_sin_poder_escribir_no_falla(monkeypatch, carpeta):
    def falla(*a, **k):
        raise OSError("solo lectura")
    monkeypatch.setattr(Path, "touch", falla)
    almacen.marcar_usado(pr.ejemplo())
    assert not almacen.esta_usado(pr.ejemplo())


@pytest.mark.parametrize("ident", ["Example_Protocol", "example.protocol", "a--b", "x" * 65])
def test_un_id_de_protocolo_no_valido_no_se_importa(ident, tmp_path):
    fuera = tmp_path / "p.json"
    fuera.write_text(json.dumps(dict(pr.ejemplo(), id=ident)), encoding="utf-8")
    with pytest.raises(ValueError):
        almacen.importar(fuera)
    assert {r.clave for r in pr.validar(dict(pr.ejemplo(), id=ident))} == {"studio.err_id_protocolo"}


def test_ids_parecidos_viven_en_archivos_distintos(carpeta, tmp_path):
    for ident in ("example-protocol", "example_protocol"):
        fuera = tmp_path / f"{ident}.json"
        fuera.write_text(pr.a_json(dict(pr.ejemplo(), id=ident)), encoding="utf-8")
        almacen.importar(fuera)
    assert sorted(r.name for r in carpeta.glob("*.json")) == [
        "example-protocol-v1.json", "example_protocol-v1.json"]
    assert sorted(p["id"] for p in almacen.listar()) == ["example-protocol", "example_protocol"]


def test_no_se_escribe_sobre_un_archivo_con_otro_id(carpeta):
    p = almacen.guardar(_propio())
    (carpeta / f"{p['id']}-v1.json").write_text(json.dumps({"id": "otro"}), encoding="utf-8")
    cambio = json.loads(json.dumps(p))
    cambio["stops"] = ["Matte"]
    with pytest.raises(ValueError):
        almacen.guardar(cambio)
    assert json.loads((carpeta / f"{p['id']}-v1.json").read_text(encoding="utf-8")) == {"id": "otro"}
    assert not [r for r in carpeta.iterdir() if r.name.endswith(".tmp")]


def test_el_id_vacio_solo_vale_en_un_borrador():
    p = dict(pr.ejemplo(), id="")
    assert pr.validar(p) == []
    assert {r.clave for r in pr.validar(p, definitivo=True)} == {"studio.err_id_protocolo"}
    borrador = json.loads(json.dumps(pr.ejemplo()))
    borrador["levels"][1]["id"] = "_7"
    assert pr.validar(borrador) == []
    assert {r.clave for r in pr.validar(borrador, definitivo=True)} == {"studio.err_id"}


@pytest.mark.parametrize("ident", ["a=b", "P:x", "Sanction", "x: y", "a | b", "_x", "a__b", "y" * 65])
def test_ids_de_nivel_no_validos_se_rechazan(ident):
    p = json.loads(json.dumps(pr.ejemplo()))
    p["levels"][1]["id"] = ident
    assert "studio.err_id" in {r.clave for r in pr.validar(p, definitivo=True)}
    with pytest.raises(ValueError):
        pr.de_dict(p)
    q = json.loads(json.dumps(pr.ejemplo()))
    q["levels"][1]["options"][0]["id"] = ident
    assert "studio.err_id" in {r.clave for r in pr.validar(q, definitivo=True)}


def test_fijar_ids_da_ids_validos_aunque_el_texto_sea_largo_o_raro():
    p = pr.nuevo("_" * 30 + "Ñ" * 50)
    p["levels"] = [{"id": "_1", "question": "¿" + "a" * 80 + "?", "options": [
        {"id": "_2", "label": "日本", "role": "attack"},
        {"id": "_3", "label": "b" * 70, "role": "defence"}]}]
    fijo = pr.fijar_ids(p)
    assert pr.validar(fijo, definitivo=True) == []
    assert fijo["id"].startswith("n") or fijo["id"].startswith("x-")
    assert [o["id"] for o in fijo["levels"][0]["options"]] == ["x", "b" * 40]


def test_level_y_q_level_vuelven_cada_una_a_su_clave(tmp_path):
    from karlos_core.models.annotation import Annotation
    p = pr.nuevo("Preguntas")
    p["levels"] = [
        {"id": "_1", "question": "Action", "options": [
            {"id": "_2", "label": "Attack", "role": "attack"}]},
        {"id": "_3", "question": "Level", "options": [{"id": "_4", "label": "High"},
                                                      {"id": "_5", "label": "Low"}]},
        {"id": "_6", "question": "Q level", "options": [{"id": "_7", "label": "One"},
                                                        {"id": "_8", "label": "Two"}]},
    ]
    p = pr.con_huella(pr.fijar_ids(p))
    assert [n["id"] for n in p["levels"]] == ["action", "level", "q_level"]
    _con_studio(p)
    libro_combate = catalogo.activo().salidas().libro_del_combate()
    ruta = tmp_path / "preguntas.xlsx"
    filas = [Annotation(athlete="AKA", category="ATTACK", subcategory="", technique="Attack",
                        f_start=10, f_end=20, round=1,
                        sport_specific_data={"q:level": "High", "q:q_level": "Two"})]
    libro_combate.escribir(ruta, filas, video="v.mp4", fps=30.0)
    from karlos_core.tests.apoyo_libro import celdas
    datos = celdas(ruta)
    fuentes = {f["source"]: f["column"] for f in datos["dictionary"] if f["sheet"] == "events" and f["source"]}
    assert (fuentes["q:level"], fuentes["q:q_level"]) == ("q_level", "q_q_level")
    assert (datos["events"][0]["q_level"], datos["events"][0]["q_q_level"]) == ("High", "Two")
    leidas = libro_combate.leer(ruta)[1]
    assert leidas[0].sport_specific_data == {"q:level": "High", "q:q_level": "Two"}


def test_el_escape_de_columnas_es_inyectivo(tmp_path):
    import re
    from karlos_core.models.annotation import Annotation
    from karlos_salidas import libro_combate
    from karlos_salidas.esquema_libro import construir
    _con_studio()
    claves = ["q:side", "q:level", "q:q_level", "q:q_q_level", "q:Q_x", "q:phase", "q:x_q_", "q:Q X", "q:q-x"]
    fila = Annotation(athlete="AKA", category="ATTACK", subcategory="", technique="Attack", f_start=1, f_end=2,
                      sport_specific_data={k: f"v{n}" for n, k in enumerate(claves)})
    sesion = libro_combate.preparar([fila], fps=30.0)
    esquema, mapa = construir(catalogo.activo(), [sesion])
    columnas = [mapa[k] for k in claves]
    assert len(set(columnas)) == len(columnas)
    assert all(re.fullmatch(r"[a-z0-9_]+", c) and not re.search(r"_x_[0-9a-f]{4,}", c) for c in columnas)
    assert {c.fuente: c.nombre for c in esquema["events"] if c.fuente} == {k: mapa[k] for k in mapa if k.startswith("q:") or k in {c.fuente for c in esquema["events"]}}
    ruta = tmp_path / "x.xlsx"
    libro_combate.escribir(ruta, [fila], fps=30.0)
    assert libro_combate.leer(ruta)[1][0].sport_specific_data == fila.sport_specific_data


def test_cambiar_de_deporte_cierra_antes_de_activar(monkeypatch):
    from karlos_core import main
    _con_studio()
    otro = json.loads(json.dumps(pr.ejemplo()))
    otro["stops"] = ["Break", "Time"]
    otro = pr.con_huella(otro)
    orden = []

    class _Anterior:
        def cerrar(self):
            orden.append(("cerrar", huella_de(catalogo.activo())))
            return True

    def activar():
        orden.append(("activar", huella_de(catalogo.activo())))
        return STUDIO.activar(otro)

    monkeypatch.setattr(main, "abrir_anotador", lambda deporte: orden.append(
        ("abrir", deporte, huella_de(catalogo.paquete(deporte)))))
    main.cambiar_de_deporte(_Anterior(), activar)
    viejo = pr.ejemplo()["fingerprint"]
    assert orden == [("cerrar", viejo), ("activar", viejo), ("abrir", "custom", otro["fingerprint"])]
    orden.clear()
    main.cambiar_de_deporte(_Anterior(), "karate")
    assert [o[0] for o in orden] == ["cerrar", "abrir"] and orden[1][1] == "karate"


def _malformados():
    base = pr.ejemplo()

    def con(**cambios):
        p = json.loads(json.dumps(base))
        p.update(cambios)
        return p

    def nivel(i, **cambios):
        p = json.loads(json.dumps(base))
        p["levels"][i].update(cambios)
        return p

    return [
        con(format="1"),
        con(version=True),
        con(id=7),
        con(name=["x"]),
        con(competitors="Red"),
        con(rounds=[1]),
        con(levels="abc"),
        con(levels=["x"]),
        nivel(1, options="ab"),
        nivel(1, options=[["left"]]),
        nivel(2, when="x"),
        con(points={"level": "result", "values": [1]}),
        con(points={"level": "result", "values": {"scored": True}}),
        con(stops="Break"),
        con(states=["fighting"]),
        con(fingerprint=5),
        nivel(0, options=[{"id": "attack", "label": "Attack"}]),
        [base],
    ]


def test_las_entradas_malformadas_dan_value_error_y_no_rompen_la_lista(carpeta):
    malformados = _malformados()
    assert len(malformados) >= 15
    for p in malformados:
        with pytest.raises(ValueError):
            pr.de_dict(p)
        with pytest.raises(ValueError):
            pr.de_json(json.dumps(p))
    almacen.guardar(_propio())
    for i, p in enumerate(malformados):
        (carpeta / f"roto{i}-v1.json").write_text(json.dumps(p), encoding="utf-8")
    (carpeta / "anidado-v1.json").write_text("[" * 100000 + "]" * 100000, encoding="utf-8")
    (carpeta / "enorme-v1.json").write_text(pr.a_json(dict(pr.ejemplo(), id="enorme"))
                                             + " " * (1 << 20), encoding="utf-8")
    assert [p["name"] for p in almacen.listar()] == ["Judo de teste"]
    assert almacen.buscar(pr.ejemplo()["fingerprint"]) is not None
    assert almacen.buscar(pr.huella(dict(pr.ejemplo(), stops=["B"]))) is None


def test_stops_como_texto_se_rechaza():
    with pytest.raises(ValueError):
        pr.de_dict(dict(pr.ejemplo(), stops="Break"))
    assert pr.de_dict(dict(pr.ejemplo(), stops=["Break"]))["stops"] == ["Break"]


def test_nfc_nfd_y_ancho_cero_dan_la_misma_huella():
    nfc = unicodedata.normalize("NFC", "Izquierdá")
    nfd = unicodedata.normalize("NFD", "Izquierdá")
    assert nfc != nfd
    huellas = set()
    for etiqueta in (nfc, nfd, "Izquierdá", "Izquierdá"):
        p = json.loads(json.dumps(pr.ejemplo()))
        p["levels"][1]["options"][0]["label"] = etiqueta
        huellas.add(pr.huella(p))
        assert pr.normalizar(p)["levels"][1]["options"][0]["label"] == nfc
    assert len(huellas) == 1
    for otra in (nfd, "Izquierdá", "Izquier‎dá", "ＩＺＱＵＩＥＲＤÁ"):
        p = json.loads(json.dumps(pr.ejemplo()))
        p["levels"][1]["options"][0]["label"] = nfc
        p["levels"][1]["options"][1]["label"] = otra
        assert "studio.err_repetida" in {r.clave for r in pr.validar(p)}


def test_paradas_y_estados_repetidos_por_unicode_se_rechazan():
    p = dict(pr.ejemplo(), stops=["Mátte", unicodedata.normalize("NFD", "Mátte")])
    assert "studio.err_parada_repetida" in {r.clave for r in pr.validar(p)}
    p = dict(pr.ejemplo(), stops=["Matte", "Mat‎te"])
    assert "studio.err_parada_repetida" in {r.clave for r in pr.validar(p)}
    estados = dict(pr.ROTULOS_DE_ESTADO, stoppage="Fighting‎")
    p = dict(pr.ejemplo(), states=estados)
    assert "studio.err_estados_iguales" in {r.clave for r in pr.validar(p)}


def test_la_misma_forma_escrita_de_otra_manera_da_la_misma_huella():
    base = pr.ejemplo()["fingerprint"]
    sin_cero = json.loads(json.dumps(pr.ejemplo()))
    del sin_cero["points"]["values"]["not_scored"]
    assert pr.huella(sin_cero) == base
    assert pr.normalizar(sin_cero)["points"]["values"] == {"scored": 1, "not_scored": 0}
    p = json.loads(json.dumps(pr.ejemplo()))
    p["levels"][0]["options"].append({"id": "block", "label": "Block", "role": "defence"})
    p["levels"][2]["when"]["options"] = ["block", "attack"]
    q = json.loads(json.dumps(p))
    q["levels"][2]["when"]["options"] = ["attack", "block", "attack"]
    assert pr.huella(p) == pr.huella(q)
    assert pr.normalizar(q)["levels"][2]["when"]["options"] == ["attack", "block"]
    ajeno = json.loads(json.dumps(pr.ejemplo()))
    ajeno["points"]["values"] = {"scored": 1, "nada": 0}
    assert "studio.err_puntos" in {r.clave for r in pr.validar(ajeno)}


def test_la_huella_de_los_ejemplos_es_la_escrita():
    ejemplo = json.loads((EJEMPLOS / "protocols" / "example_protocol.json").read_text(encoding="utf-8"))
    assert pr.huella(ejemplo) == ejemplo["fingerprint"] == pr.de_dict(ejemplo)["fingerprint"]
    registros = sorted((EJEMPLOS / "scripted_bouts" / "custom").glob("*.karlos"))
    assert len(registros) == 3
    for ruta in registros:
        copia = json.loads(ruta.read_text(encoding="utf-8"))["protocolo"]
        assert pr.huella(copia) == copia["fingerprint"] == ejemplo["fingerprint"]
        assert STUDIO.comprobar(copia)["fingerprint"] == copia["fingerprint"]


def _registro(tmp_path):
    from karlos_core.controllers.session_manager import SessionManager
    _con_studio()
    return Path(SessionManager().save_session(str(tmp_path / "reg.mp4"), {}, None, None, _filas()))


@pytest.mark.parametrize("cambio", [{"name": "Judo"}, {"version": 3}])
def test_la_misma_huella_con_otro_nombre_o_version_es_ajena(cambio, tmp_path):
    from karlos_core.controllers.session_manager import SessionManager
    ruta = _registro(tmp_path)
    assert SessionManager.deporte_ajeno(ruta) is None
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    datos["protocolo"].update(cambio)
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    assert datos["protocolo"]["fingerprint"] == huella_de(catalogo.activo())
    assert SessionManager.deporte_ajeno(ruta) == "custom"


def test_un_protocolo_guardado_que_no_es_un_dict_se_ignora(tmp_path):
    from karlos_core.controllers.session_manager import SessionManager
    ruta = _registro(tmp_path)
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    datos["protocolo"] = ["x"]
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    assert SessionManager.protocolo_de_ruta(ruta) is None
    assert SessionManager.deporte_ajeno(ruta) == "custom"


def _copias_malas():
    otra_huella = dict(pr.ejemplo(), fingerprint="0" * 64)
    sin_niveles = dict(pr.ejemplo(), levels=[])
    sin_niveles.pop("fingerprint")
    sin_normalizar = dict(pr.ejemplo(), name="Example  protocol")
    return [otra_huella, sin_niveles, sin_normalizar, ["x"]]


@pytest.mark.parametrize("copia", _copias_malas())
def test_comprobar_rechaza_copias_malas_y_no_se_cambia_de_protocolo(copia, monkeypatch):
    from karlos_core.controllers.anotador.sesiones import SesionesMixin
    from karlos_core.utils.i18n import I18n
    _con_studio()
    with pytest.raises(ValueError):
        STUDIO.comprobar(copia)
    with pytest.raises(ValueError):
        STUDIO.activar(copia)
    avisos, llamadas = [], []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a: avisos.append(a[2])))
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a: QMessageBox.Yes))
    yo = SimpleNamespace(window=None, _i18n=I18n(), al_cambiar_de_deporte=llamadas.append)
    assert SesionesMixin._ofrecer_su_protocolo(yo, "/v/reg.mp4", copia) is True
    assert llamadas == []
    assert avisos == [I18n().t("sesion.protocolo_ilegible", nome="reg.mp4")]
    assert huella_de(catalogo.activo()) == pr.ejemplo()["fingerprint"]


def test_ofrecer_su_protocolo_activa_solo_cuando_ya_se_ha_cerrado(monkeypatch):
    from karlos_core.controllers.anotador.sesiones import SesionesMixin
    from karlos_core.utils.i18n import I18n
    _con_studio()
    otro = json.loads(json.dumps(pr.ejemplo()))
    otro["stops"] = ["Break", "Time"]
    otro = pr.con_huella(otro)
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a: QMessageBox.Yes))
    vistas = []

    def cambiar(deporte):
        vistas.append(huella_de(catalogo.activo()))
        vistas.append(deporte())
        vistas.append(huella_de(catalogo.paquete("custom")))

    yo = SimpleNamespace(window=None, _i18n=I18n(), al_cambiar_de_deporte=cambiar)
    assert SesionesMixin._ofrecer_su_protocolo(yo, "/v/reg.mp4", otro) is True
    assert vistas == [pr.ejemplo()["fingerprint"], "custom", otro["fingerprint"]]
