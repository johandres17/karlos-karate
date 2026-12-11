from __future__ import annotations

from karlos_core.controllers.session_manager import SessionManager
from karlos_core.utils.app_logging import get_logger

_log = get_logger("karlos_core.controllers.annotation_controller")


class ParadasMixin:
    def _paradas_ordenadas(self) -> list[tuple[int, int]]:
        tramos: list[tuple[int, int]] = []
        for a in sorted(self.window.table_view.records,
                        key=lambda x: int(x.f_start)):
            if getattr(a, "category", "") != "REFEREE STOP":
                continue
            ini, fin = int(a.f_start), int(a.f_end)
            if tramos and abs(tramos[-1][0] - ini) < 30:
                continue
            tramos.append((ini, fin))
        return tramos

    def _paradas_guardadas(self, video: str) -> tuple[int, int]:
        ruta = self.session_manager.ruta_de_sesion(video)
        if ruta is None:
            return 0, 0
        datos = SessionManager._read_session_json(ruta) or {}
        anotaciones = datos.get("annotations", [])
        paradas = sum(1 for a in anotaciones
                      if a.get("category") == "REFEREE STOP")
        return len(anotaciones), paradas
