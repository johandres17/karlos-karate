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

    _PARADA_NOMBRE = {"Referee": "paradas.n_referee",
                      "VR": "paradas.n_vr", "Injury": "paradas.n_injury"}

    def _calificar_parada(self, tipo: str, filas: list | None = None) -> bool:
        tabla = self.window.table_view
        clonada = ""
        if filas is None:
            f = int(self.video_manager.current_frame)
            atleta = self.window.annotation_panel.athlete
            filas = [i for i, a in enumerate(tabla.records)
                     if getattr(a, "category", "") == "REFEREE STOP"
                     and int(a.f_start) <= f <= int(a.f_end)]
            if filas and all(tabla.records[i].athlete != atleta for i in filas):
                import dataclasses
                from karlos_core.controllers.undo_commands import \
                    AddAnnotationCommand
                socio = tabla.records[filas[0]]
                nueva = dataclasses.replace(
                    socio, athlete=atleta, technique=tipo, notes="",
                    sport_specific_data=dict(socio.sport_specific_data or {}))
                self.undo_stack.push(AddAnnotationCommand(nueva, tabla))
                filas = filas + [len(tabla.records) - 1]
                clonada = self._i18n.t("paradas.clonada", atleta=atleta, socio=str(socio.athlete))
        dentro = [i for i in filas if 0 <= i < len(tabla.records)]
        if not dentro:
            return False
        for i in dentro:
            tabla.update_record(i, technique=tipo)
        self._refrescar_log()
        self._save_session()
        nombre = (self._i18n.t(self._PARADA_NOMBRE[tipo])
                  if tipo in self._PARADA_NOMBRE else tipo)
        self.window.set_status_message(self._i18n.t(
            "paradas.marcada", nome=nombre, n=str(len(dentro)),
            filas=self._i18n.t("paradas.filas" if len(dentro) != 1 else "paradas.fila"),
            clonada=clonada))
        return True

    def _paradas_guardadas(self, video: str) -> tuple[int, int]:
        ruta = self.session_manager.ruta_de_sesion(video)
        if ruta is None:
            return 0, 0
        datos = SessionManager._read_session_json(ruta) or {}
        anotaciones = datos.get("annotations", [])
        paradas = sum(1 for a in anotaciones
                      if a.get("category") == "REFEREE STOP")
        return len(anotaciones), paradas
