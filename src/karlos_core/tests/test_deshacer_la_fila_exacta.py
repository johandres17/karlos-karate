from __future__ import annotations

import dataclasses

from karlos_core.controllers.undo_commands import AddAnnotationCommand
from karlos_core.models.annotation import Annotation


class _Tabla:
    def __init__(self) -> None:
        self.records: list[Annotation] = []

    def add_annotation(self, anotacion: Annotation) -> None:
        self.records.append(anotacion)

    def remove_row(self, indice: int) -> None:
        self.records.pop(indice)


def _fila(atleta: str, tecnica: str, inicio: int) -> Annotation:
    return Annotation(athlete=atleta, category="ATTACK", subcategory="PUNCHES",
                      technique=tecnica, f_start=inicio, f_end=inicio + 10)


def _anadida(tabla: _Tabla, fila: Annotation) -> AddAnnotationCommand:
    orden = AddAnnotationCommand(fila, tabla)
    orden.redo()
    return orden


def test_deshacer_quita_la_fila_que_se_anadio_y_no_la_ultima_del_atleta():
    tabla = _Tabla()
    orden = _anadida(tabla, _fila("AKA", "Jab", 100))
    tabla.add_annotation(_fila("AKA", "Cross", 200))
    tabla.add_annotation(_fila("AO", "Hook", 300))
    orden.undo()
    assert [a.technique for a in tabla.records] == ["Cross", "Hook"]


def test_deshacer_encuentra_la_fila_aunque_se_haya_editado():
    tabla = _Tabla()
    original = _fila("AKA", "Jab", 100)
    orden = _anadida(tabla, original)
    tabla.records[0] = dataclasses.replace(original, level="Head")
    tabla.add_annotation(_fila("AKA", "Cross", 200))
    orden.undo()
    assert [a.technique for a in tabla.records] == ["Cross"]
    orden.redo()
    assert [(a.technique, a.level) for a in tabla.records] == [("Cross", ""), ("Jab", "Head")]


def test_deshacer_no_quita_otra_fila_si_la_suya_ya_no_esta():
    tabla = _Tabla()
    orden = _anadida(tabla, _fila("AKA", "Jab", 100))
    tabla.records.clear()
    tabla.add_annotation(_fila("AKA", "Cross", 200))
    orden.undo()
    assert [a.technique for a in tabla.records] == ["Cross"]


def test_la_copia_de_una_parada_para_el_otro_atleta_no_se_confunde_con_la_original():
    tabla = _Tabla()
    del_aka = _fila("AKA", "Referee", 100)
    tabla.add_annotation(del_aka)
    orden = _anadida(tabla, dataclasses.replace(del_aka, athlete="AO"))
    tabla.records[1] = dataclasses.replace(tabla.records[1], technique="VR")
    orden.undo()
    assert [(a.athlete, a.technique) for a in tabla.records] == [("AKA", "Referee")]
