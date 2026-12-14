from __future__ import annotations

import ast
import importlib.util
import shutil
import sys
from pathlib import Path

import pytest
from openpyxl import load_workbook

from karlos_core import catalogo
from karlos_core.models.annotation import Annotation
from karlos_salidas import libro_combate

RAIZ = Path(__file__).resolve().parents[3]
EJEMPLOS = RAIZ / "examples"
ILUSTRATIVO = EJEMPLOS / "illustrative_bout" / "illustrative_bout_combined.xlsx"
GAM_JEOM = EJEMPLOS / "scripted_bouts" / "taekwondo" / "scripted_bout_gam_jeom.xlsx"
CARGADOS: dict = {}


def cargar(ruta: Path):
    if ruta not in CARGADOS:
        spec = importlib.util.spec_from_file_location(f"_verificacion_{ruta.stem}", ruta)
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        CARGADOS[ruta] = modulo
    return CARGADOS[ruta]


def check_workbook():
    return cargar(RAIZ / "verification" / "check_workbook.py")


def check_calculations():
    return cargar(RAIZ / "verification" / "check_calculations.py")


@pytest.fixture
def deporte():
    estado = catalogo.CATALOGO.estado()
    yield catalogo.establecer
    catalogo.CATALOGO.reponer(estado)


def test_el_esquema_publicado_es_el_que_genera_el_guion():
    generador = cargar(RAIZ / "scripts" / "make_workbook_schema.py")
    publicado = (RAIZ / "docs" / "karlos_workbook_schema.json").read_text(encoding="utf-8")
    assert generador.text() == publicado


@pytest.mark.parametrize("guion", ["check_workbook.py", "check_calculations.py"])
def test_los_comprobadores_no_importan_el_programa(guion):
    arbol = ast.parse((RAIZ / "verification" / guion).read_text(encoding="utf-8"))
    nombres = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            nombres.update(a.name.split(".")[0] for a in nodo.names)
        elif isinstance(nodo, ast.ImportFrom):
            nombres.add((nodo.module or "").split(".")[0])
    ajenos = {n for n in nombres if n not in sys.stdlib_module_names and n != "openpyxl"}
    assert not ajenos


def test_todos_los_libros_de_los_ejemplos_pasan(capsys):
    assert check_workbook().main([str(EJEMPLOS)]) == 0
    assert "FAILED" not in capsys.readouterr().out


def _hoja(wb, nombre):
    ws = wb[nombre]
    cabecera = [c.value for c in ws[1]]
    return ws, {nombre: i + 1 for i, nombre in enumerate(cabecera)}


def _quitar_hoja(wb):
    del wb["tm_states"]


def _cambiar_orden(wb):
    ws, col = _hoja(wb, "events")
    for fila in ws.iter_rows():
        a, b = fila[col["start_s"] - 1], fila[col["duration_s"] - 1]
        a.value, b.value = b.value, a.value


def _tipo_equivocado(wb):
    ws, col = _hoja(wb, "events")
    ws.cell(row=2, column=col["start_frame"], value="234 frames")


def _sesion_huerfana(wb):
    ws, col = _hoja(wb, "events")
    ws.cell(row=2, column=col["session_key"], value="another_bout__default__1")


def _codigo_ajeno(wb):
    ws, col = _hoja(wb, "events")
    ws.cell(row=2, column=col["category"], value="NOT A CATEGORY")


def _formula(wb):
    ws, col = _hoja(wb, "events")
    ws.cell(row=2, column=col["duration_s"], value="=1+1")


def _marca_en_codificada(wb):
    ws, col = _hoja(wb, "events")
    ws.cell(row=2, column=col["score"], value="N/A")


def _marca_en_codebook(wb):
    ws, col = _hoja(wb, "codebook")
    ws.cell(row=2, column=col["label"], value="nan")


DAÑOS = {
    "falta una hoja": (_quitar_hoja, "sheets and their order"),
    "columnas en otro orden": (_cambiar_orden, "columns and their order"),
    "celda de otro tipo": (_tipo_equivocado, "each cell has the type of its column"),
    "session_key huérfana": (_sesion_huerfana, "every session_key of a row exists in bouts"),
    "código fuera del codebook": (_codigo_ajeno, "every coded value is in the codebook"),
    "celda con fórmula": (_formula, "no cell holds a formula"),
    "marca de ausencia en columna codificada": (_marca_en_codificada, "no missing-value mark in a coded column"),
    "marca de ausencia en el codebook": (_marca_en_codebook, "no missing-value mark in the codebook"),
}


@pytest.mark.parametrize("daño", list(DAÑOS))
def test_cada_daño_hace_fallar_el_libro(daño, tmp_path, capsys):
    estropear, comprobacion = DAÑOS[daño]
    ruta = tmp_path / "broken.xlsx"
    shutil.copy(ILUSTRATIVO, ruta)
    wb = load_workbook(ruta)
    estropear(wb)
    wb.save(ruta)
    modulo = check_workbook()
    informe = modulo.check(ruta, modulo.schema_of())
    assert informe.checks[comprobacion][1]
    assert modulo.main([str(ruta)]) == 1
    capsys.readouterr()


def test_marca_de_ausencia_en_texto_libre_solo_avisa(tmp_path, capsys):
    ruta = tmp_path / "notes.xlsx"
    shutil.copy(ILUSTRATIVO, ruta)
    wb = load_workbook(ruta)
    ws, col = _hoja(wb, "events")
    ws.cell(row=2, column=col["notes"], value="NULL")
    wb.save(ruta)
    modulo = check_workbook()
    informe = modulo.check(ruta, modulo.schema_of())
    assert not informe.failed()
    assert any("events" in w and "notes" in w and "row 2" in w for w in informe.warnings)
    assert modulo.main([str(ruta)]) == 0
    capsys.readouterr()


def test_none_y_na_kata_no_son_marcas_de_ausencia():
    marcas = check_workbook().MISSING_MARKS
    assert "NONE" not in marcas and "N/A (Kata)" not in marcas and "None" in marcas


def test_un_valor_derivado_alterado_se_detecta(tmp_path):
    ruta = tmp_path / "altered.xlsx"
    shutil.copy(ILUSTRATIVO, ruta)
    wb = load_workbook(ruta)
    ws, col = _hoja(wb, "events")
    ws.cell(row=3, column=col["active_time_s"], value=ws.cell(row=3, column=col["active_time_s"]).value + 0.5)
    wb.save(ruta)
    resultado = check_calculations().recalculate(ruta)
    assert resultado["checks"] - resultado["reproduced"] == 1


def _escribir_y_recalcular(ruta, anotaciones, **kw):
    libro_combate.escribir(ruta, anotaciones, force=True, **kw)
    resultado = check_calculations().recalculate(ruta)
    assert resultado["checks"] and resultado["reproduced"] == resultado["checks"]
    return libro_combate.tablas(ruta)[0]


def _karate(**kw):
    base = dict(athlete="AKA", category="ATTACK", subcategory="HAND TECHNIQUES", technique="Gyaku Tsuki",
                level="Chudan", f_start=100, f_end=110, score="NONE",
                sport_specific_data={"base_technique": "Tsuki", "stance": "Rear", "action_type": "Direct"})
    base.update(kw)
    return Annotation(**base)


def test_sin_marcas_del_combate_el_tiempo_parado_usa_30_fotogramas(tmp_path, deporte):
    deporte("karate")
    datos = _escribir_y_recalcular(tmp_path / "unmarked.xlsx", [
        _karate(f_start=100, f_end=110),
        _karate(category="REFEREE STOP", subcategory="MATCH STATES", technique="Referee", level="",
                f_start=200, f_end=500, sport_specific_data={}),
        _karate(athlete="AO", f_start=600, f_end=620)], fps=25.0)
    combate = datos["bouts"][0]
    assert combate["fight_start_frame"] is None
    assert (combate["stopped_time_s"], combate["active_time_s"]) == (10.0, 0)


def test_un_registro_a_180_s_justos_esta_en_minute_4(tmp_path, deporte):
    deporte("karate")
    datos = _escribir_y_recalcular(tmp_path / "minute_4.xlsx", [
        _karate(f_start=100, f_end=110), _karate(f_start=5400, f_end=5410)],
        fps=30.0, fight_start=0, fight_end=6000)
    assert [f["period"] for f in datos["events"]] == ["Minute_1", "Minute_4"]


def test_una_sancion_sin_duracion_en_el_tecnico_tactico(tmp_path, deporte):
    deporte("karate")
    datos = _escribir_y_recalcular(tmp_path / "penalty.xlsx", [
        _karate(f_start=100, f_end=100),
        _karate(category="PENALTY", subcategory="Procedure", technique="Chui (1st)", level="", f_start=300,
                f_end=300, sport_specific_data={})],
        bout_info={"analysis": "technical_tactical"}, fps=30.0, fight_start=0, fight_end=6000)
    assert [f["duration_s"] for f in datos["events"]] == [0, 0]


def test_los_dos_gam_jeom_del_taekwondo_se_recalculan():
    resultado = check_calculations().recalculate(GAM_JEOM)
    assert resultado["checks"] and resultado["reproduced"] == resultado["checks"]
    wb = load_workbook(GAM_JEOM, read_only=True)
    filas = list(wb["events"].iter_rows(values_only=True))
    cuentas = list(wb["tt_counts"].iter_rows(values_only=True))
    wb.close()
    acciones = {dict(zip(filas[0], f))["action"] for f in filas[1:]}
    assert {"Referee Stop - Gam-jeom", "Referee Stop - Gam-jeom (passivity, last 10 s)"} <= acciones
    paradas = {dict(zip(cuentas[0], f))["item"] for f in cuentas[1:]
               if dict(zip(cuentas[0], f))["dimension_key"] == "referee_stop"}
    assert paradas == {"Referee Stop - Gam-jeom", "Referee Stop - Gam-jeom (passivity, last 10 s)"}
