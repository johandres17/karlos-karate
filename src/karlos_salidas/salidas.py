from __future__ import annotations

from typing import Any


class SalidasComunes:
    def libro_del_combate(self) -> Any:
        from karlos_salidas import libro_combate
        return libro_combate

    def exportador(self) -> Any:
        from karlos_salidas.export_manager import ExportManager
        return ExportManager()


SALIDAS = SalidasComunes()
