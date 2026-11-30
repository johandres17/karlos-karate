from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QObject, Signal

from karlos_core.models.annotation import Annotation
from karlos_core.controllers.undo_commands import AddAnnotationCommand
from karlos_core import catalogo
from karlos_core.formato import COMPETIDORES, PRIMERO, SEGUNDO


def sanciones_por_competidor(filas) -> tuple[int, int]:
    deporte = catalogo.activo()
    a, b = (c.codigo for c in deporte.competidores)
    cuenta = {a: 0, b: 0}
    for f in filas:
        if deporte.es_sancion(f) and f.athlete in cuenta:
            cuenta[f.athlete] += 1
    return cuenta[a], cuenta[b]


class FoulController(QObject):
    foul_registered = Signal()

    def __init__(
        self,
        table_view,
        undo_stack,
        window,
        annotation_panel,
        video_manager,
        bout_info: dict[str, str],
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._tv = table_view
        self._undo_stack = undo_stack
        self._win = window
        self._ap = annotation_panel
        self._vm = video_manager
        self._bout_info = bout_info


    def _sanciones(self):
        es_sancion = catalogo.activo().es_sancion
        filas = [r for r in (self._tv.records or []) if es_sancion(r)]
        return sorted(filas, key=lambda r: int(r.f_start or 0))

    def get_count(self, athlete: str) -> int:
        return sum(1 for r in self._sanciones() if r.athlete == athlete)

    @property
    def aka_fouls(self) -> int:
        return self.get_count(PRIMERO)

    @property
    def ao_fouls(self) -> int:
        return self.get_count(SEGUNDO)

    def resincronizar(self) -> int:
        grado = catalogo.activo().reglamento.grado
        cuenta = dict.fromkeys(COMPETIDORES, 0)
        corregidas = 0
        for fila in self._sanciones():
            if fila.athlete not in cuenta:
                continue
            cuenta[fila.athlete] += 1
            if fila.category != "PENALTY":
                continue
            correcto = grado(cuenta[fila.athlete])
            if fila.technique != correcto:
                fila.technique = correcto
                try:
                    idx = self._tv.records.index(fila)
                    self._tv.replace_record(idx, fila)
                except (ValueError, AttributeError):
                    pass
                corregidas += 1
        return corregidas


    @property
    def descalifica(self) -> int:
        return len(catalogo.activo().reglamento.escalera_de_faltas)

    def ya_descalificado(self, athlete: str) -> bool:
        return self.get_count(athlete) >= self.descalifica

    def register_foul(self, infraction_type: str) -> None:
        athlete = self._ap.athlete

        f_aqui = int(self._vm.current_frame)
        count = 1 + sum(1 for r in self._sanciones()
                        if r.athlete == athlete and int(r.f_start or 0) <= f_aqui)

        label = catalogo.activo().reglamento.grado(count)

        ordinal = self._ordinal(count)

        current_frame = self._vm.current_frame

        annotation = Annotation(
            athlete=athlete,
            category="PENALTY",
            subcategory=infraction_type,
            technique=label,
            level="",
            score="",
            f_start=current_frame,
            f_end=current_frame,
            duration_s=0.0,
            round=int(self._bout_info.get("current_round", 1) or 1),
            fight_f_start=self._vm.fight_start,
            fight_f_end=self._vm.fight_end,
            fight_dur_s=(
                self._vm.fight_duration_s() if self._vm.fight_start else 0.0
            ),
            active_play_s=None,
            video_file="",
            notes="",
            status="Ready",
            bout_id=self._bout_info.get("bout_id", ""),
            bout_event=self._bout_info.get("bout_event", ""),
            bout_number=self._bout_info.get("bout_number", ""),
            bout_round=self._bout_info.get("bout_round", ""),
            athlete_a_name=self._bout_info.get("athlete_a_name", ""),
            athlete_a_origin=self._bout_info.get("athlete_a_origin", ""),
            athlete_b_name=self._bout_info.get("athlete_b_name", ""),
            athlete_b_origin=self._bout_info.get("athlete_b_origin", ""),
            weight_category=self._bout_info.get("weight_category", ""),
        )

        self._undo_stack.push(
            AddAnnotationCommand(annotation, self._tv)
        )

        self._win.set_status_message(
            f"{infraction_type} foul — {athlete}, {ordinal} time → {label}"
        )

        self.resincronizar()

        self.foul_registered.emit()


    @staticmethod
    def _ordinal(n: int) -> str:
        if n == 1:
            return "1st"
        elif n == 2:
            return "2nd"
        elif n == 3:
            return "3rd"
        return f"{n}th"