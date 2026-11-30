from __future__ import annotations

from karlos_core import catalogo
from karlos_core.utils.i18n import I18n


class GuiaMixin:

    def _abrir_guia(self) -> None:
        self._arbol = catalogo.activo().arbol()
        self._pintar_guia()

    def _pintar_guia(self) -> None:
        panel = self.window.guided_panel
        arbol = getattr(self, "_arbol", None)
        if arbol is None:
            panel.ocultar()
            return
        paso = arbol.paso_actual()
        if paso is None:
            panel.ocultar()
            return
        n, total = arbol.profundidad()
        cabecera = self._i18n.t("guia.accion")
        panel.mostrar_paso(paso.pregunta, paso.opciones, n, total, cabecera,
                           arbol.respuestas(), paso.grupos)

    def _guia_tecla(self, tecla: str) -> bool:
        if tecla.isdigit() and self._en_modo_fases():
            return self._tecla_de_fase(tecla)
        if not self._en_modo_pro() or not tecla.isdigit():
            return False
        arbol = getattr(self, "_arbol", None)
        if arbol is None:
            if not self._modo_eventos():
                return False
            self._marcar_inicio()
            arbol = getattr(self, "_arbol", None)
            if arbol is None:
                return False
        clave = self.window.guided_panel.clave_de(int(tecla))
        if clave is None:
            return False
        self._guia_elegir(clave)
        return True

    def _pedir_motivo_escrito(self) -> bool:
        from PySide6.QtWidgets import QInputDialog
        texto, vale = QInputDialog.getText(
            self.window, I18n().t("pro.no_ident_titulo"), I18n().t("pro.no_ident_pregunta"))
        texto = (texto or "").strip()
        if not vale or not texto:
            return False
        self.window.annotation_panel.set_notes(texto)
        return True

    def _guia_elegir(self, clave: str) -> None:
        arbol = getattr(self, "_arbol", None)
        if arbol is None or not self._en_modo_pro():
            return
        arbol.elegir(clave)

        if arbol.descartada:
            self._arbol = None
            self.window.guided_panel.ocultar()
            self.window.set_status_message("Segment discarded")
            self._ir_a_anotacion(1)
            return

        if arbol.completa:
            self._cerrar_guia(arbol)
            return
        self._pintar_guia()

    def _cerrar_guia(self, arbol) -> None:
        if arbol.pide_motivo_escrito and not self._pedir_motivo_escrito():
            arbol.retroceder()
            self._pintar_guia()
            return
        if arbol.es_falta:
            sm = self.state_machine
            volver = None
            destino = None
            if sm.can_select_technique() and sm.f_start:
                destino = int(sm.f_start)
            if destino is not None:
                volver = self.video_manager.current_frame
                self.video_manager.goto(destino)
            if not self._confirmar_falta_tras_hansoku():
                if volver is not None:
                    self.video_manager.goto(volver)
                self._arbol = None
                self.window.guided_panel.ocultar()
                return
            self.foul_controller.register_foul(arbol.falta_tipo or "Conduct")
            if volver is not None:
                self.video_manager.goto(volver)
                sm.reset()
            self._arbol = None
            self.window.guided_panel.ocultar()
            self._ir_a_anotacion(1)
            return
        tecnica, nivel, categoria, grupo = arbol.resultado()
        if categoria == "REFEREE STOP" and self._calificar_parada(tecnica):
            self._arbol = None
            self.window.guided_panel.ocultar()
            return
        sm = self.state_machine
        if not sm.can_select_technique():
            self.window.set_status_message(I18n().t("pro.sin_inicio"))
            return
        if getattr(self, "_pro_fin", None) is None and self._modo_eventos():
            self._pro_fin = int(sm.f_start)
            self.flow_controller.evento = True
        if getattr(self, "_pro_fin", None) is None:
            self._arbol_listo = arbol
            self._aviso_sin_fin = None
            self._arbol = None
            self._mostrar_espera_de_fin(arbol)
            self.window.set_status_message(I18n().t("pro.ir_al_fin", tecnica=tecnica))
            return
        tipo_parada = getattr(arbol, "tipo_de_parada", "")
        if categoria == "REFEREE STOP" and tipo_parada:
            if not self.flow_controller.preparar_parada(tipo_parada):
                return
            self._arbol = None
            self.window.guided_panel.ocultar()
            self.video_manager.goto(int(self._pro_fin))
            self._pro_fin = None
            self.flow_controller.on_mark_end()
            self.window.set_status_message(
                I18n().t("pro.anotada", tecnica=tipo_parada, pista=self._pista_siguiente()))
            return
        puntos = "NONE"
        if arbol.puntuo:
            cat = next((c for c in self._config.categories if c.name == grupo), None)
            from karlos_core.models.technique import resolve_combat_action
            resuelta = resolve_combat_action(
                tecnica, arbol.guardia or "", self._config.combinatorial_map)
            puntos = self._config.scoring_engine.calculate_score(
                resuelta, arbol.nivel or "", cat) or "NONE"
        sm.select_technique(tecnica, nivel, puntos, categoria, grupo)
        self._arbol = None
        self.window.guided_panel.ocultar()
        fin = getattr(self, "_pro_fin", None)
        if fin is not None:
            self.video_manager.goto(int(fin))
            self._pro_fin = None
        self.flow_controller.on_mark_end()
        self.window.set_status_message(
            I18n().t("pro.anotada", tecnica=tecnica, pista=self._pista_siguiente()))

    def _pista_siguiente(self) -> str:
        if getattr(self, "_modo_eventos", lambda: False)():
            return I18n().t("tm.pista_eventos")
        return I18n().t("pro.pista_i")

    def _guia_atras(self) -> None:
        arbol = getattr(self, "_arbol", None)
        if arbol is None:
            return
        if not arbol.retroceder():
            self._arbol = None
            self.window.guided_panel.ocultar()
            self.window.set_status_message(I18n().t("pro.cancelado"))
            return
        self._pintar_guia()
