from __future__ import annotations

from karlos_core import catalogo
from karlos_core.utils.i18n import I18n


class AsistidoMixin:
    def _entrar_modo_asistido(self) -> None:
        if not self._video_path:
            self.window.set_status_message(self._i18n.t("stat.abra_video"))
            return
        self._modo_pro_on = True
        self.window.annotation_panel.mostrar_tecnicas(False)
        self.window.aplicar_modo(True)
        self._repintar_franja()
        self.window.set_pro_branding(True, self._analisis_del_combate())
        self._detener_bucle()
        self._arbol = None
        self.window.guided_panel.ocultar()
        self._actualizar_zoom()
        if getattr(self, "_en_modo_fases", lambda: False)():
            self._anunciar_analisis()
            return
        teclas = I18n().t("tm.teclas_eventos" if getattr(self, "_modo_eventos", lambda: False)()
                          else "pro.teclas_io")
        self.window.set_status_message(I18n().t(
            "pro.modo_asistido",
            atleta=catalogo.etiqueta(self.window.annotation_panel.athlete), teclas=teclas))

    def aplicar_modo_inicial(self) -> None:
        from karlos_core.views.dialogo_analisis import analisis_por_defecto
        self._poner_analisis_activo(analisis_por_defecto())
        self.window.aplicar_modo(False)

    def _en_modo_pro(self) -> bool:
        return bool(getattr(self, "_modo_pro_on", False))
