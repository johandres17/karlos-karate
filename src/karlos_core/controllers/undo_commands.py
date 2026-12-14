from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QUndoCommand

if TYPE_CHECKING:
    from karlos_core.models.annotation import Annotation
    from karlos_core.views.annotations_table import AnnotationsTable


class AddAnnotationCommand(QUndoCommand):
    def __init__(
        self,
        annotation: Annotation,
        table: AnnotationsTable,
        parent: QUndoCommand | None = None,
    ) -> None:
        super().__init__(
            f"Add {annotation.technique} [{annotation.athlete}]",
            parent,
        )
        self._annotation = annotation
        self._table = table
        self._row_id: int = 0

    def redo(self) -> None:
        self._table.add_annotation(self._annotation)
        self._row_id = len(self._table.records)

    def _fila(self) -> int:
        records = self._table.records
        for i in range(len(records) - 1, -1, -1):
            if records[i] is self._annotation:
                return i
        for i in range(len(records) - 1, -1, -1):
            if (records[i].athlete == self._annotation.athlete
                    and records[i].timestamp == self._annotation.timestamp):
                return i
        return -1

    def undo(self) -> None:
        if self._row_id <= 0:
            return
        i = self._fila()
        if i < 0:
            return
        self._annotation = self._table.records[i]
        self._table.remove_row(i)

class BorrarAnotacionCommand(QUndoCommand):
    def __init__(
        self,
        row_idx: int,
        table: AnnotationsTable,
        parent: QUndoCommand | None = None,
    ) -> None:
        registros = table.records
        ann = registros[row_idx] if 0 <= row_idx < len(registros) else None
        nombre = getattr(ann, "technique", "?") if ann else "?"
        super().__init__(f"Eliminar {nombre}", parent)
        self._row = row_idx
        self._table = table
        self._annotation = ann

    def redo(self) -> None:
        if self._annotation is not None and 0 <= self._row < len(self._table.records):
            self._table.remove_row(self._row)

    def undo(self) -> None:
        if self._annotation is None:
            return
        self._table.add_annotation(self._annotation)
        registros = self._table.records
        if self._row < len(registros) - 1:
            devuelta = registros.pop()
            registros.insert(self._row, devuelta)
            if hasattr(self._table, "refresh_all"):
                self._table.refresh_all()


class BorrarTodoCommand(QUndoCommand):
    def __init__(
        self,
        table: AnnotationsTable,
        conservar_paradas: bool = False,
        parent: QUndoCommand | None = None,
    ) -> None:
        from karlos_core.utils.i18n import I18n
        super().__init__(I18n().t("undo.apagar_todas"), parent)
        self._table = table
        self._antes = list(table.records)
        self._quedan = (
            [a for a in self._antes
             if getattr(a, "category", "") == "REFEREE STOP"]
            if conservar_paradas else [])

    def _poner(self, registros: list) -> None:
        self._table.clear_all()
        for ann in registros:
            self._table.add_annotation(ann)

    def redo(self) -> None:
        self._poner(self._quedan)

    def undo(self) -> None:
        self._poner(self._antes)


class ExtenderAnotacionCommand(QUndoCommand):
    def __init__(self, row_idx: int, table: AnnotationsTable, nuevo_fin: int,
                 fps: float, parent: QUndoCommand | None = None) -> None:
        registros = table.records
        ann = registros[row_idx] if 0 <= row_idx < len(registros) else None
        super().__init__(f"Alargar {getattr(ann, 'technique', '?')}", parent)
        self._row = row_idx
        self._table = table
        self._fin_antes = int(ann.f_end) if ann is not None else 0
        self._fin_despues = int(nuevo_fin)
        self._fps = fps if fps and fps > 0 else 30.0

    def _poner_fin(self, fin: int) -> None:
        registros = self._table.records
        if not (0 <= self._row < len(registros)):
            return
        ann = registros[self._row]
        ann.f_end = int(fin)
        ann.duration_s = (int(fin) - int(ann.f_start)) / self._fps
        if hasattr(self._table, "replace_record"):
            self._table.replace_record(self._row, ann)

    def redo(self) -> None:
        self._poner_fin(self._fin_despues)

    def undo(self) -> None:
        self._poner_fin(self._fin_antes)
