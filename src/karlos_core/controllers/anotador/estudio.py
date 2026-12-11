from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QMessageBox

from karlos_core.utils.app_logging import get_logger

_log = get_logger("karlos_core.controllers.annotation_controller")


class EstudioMixin:
    def _marcar_concluido(self, fila: int, valor: bool | None = None) -> bool:
        video = self._video_de_fila(fila)
        if not video:
            return False
        if self._avisar_otro_deporte(video):
            return False
        if valor is None:
            valor = not self.session_manager.esta_concluido(video)
        if not self.session_manager.marcar_concluido(video, valor):
            QMessageBox.information(
                self.window, self._i18n.t("dialog.concluido_titulo"),
                self._i18n.t("dialog.concluido_nada", nome=Path(video).name))
            return False
        if 0 <= fila < len(self.sessions):
            self._refresh_session_from_disk(self.sessions[fila])
            self.window.project_hub.set_sessions(self.sessions)
        nombre = Path(video).name
        self.window.set_status_message(
            self._i18n.t("stat.concluido", nome=nombre) if valor
            else self._i18n.t("stat.nao_concluido", nome=nombre))
        return True

    def _video_de_fila(self, fila: int) -> str:
        if 0 <= fila < len(self.sessions):
            return self.sessions[fila].video_path or ""
        return ""
