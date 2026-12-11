from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QMessageBox

from karlos_core.controllers.undo_commands import AddAnnotationCommand
from karlos_core.utils.merge_utils import parse_combined_level
from karlos_core.models.annotation import Annotation
from karlos_core.models.state import StateTransitionError
from karlos_core.models.technique import (
    ScoringEngine,
    TaxonomyConfig,
    Technique,
    TechniqueCategory,
    resolve_combat_action,
)
from karlos_core.views.detail_popup import DetailPopup
from karlos_core.views.referee_stop_popup import RefereeStopPopup
from karlos_core import catalogo
from karlos_core.formato import rival


def _t(clave: str, **kw) -> str:
    from karlos_core.utils.i18n import I18n
    return I18n().t(clave, **kw)


def puntos_del_gam_jeom(tipo: str, gam_jeom: dict) -> tuple[str, str]:
    if "10 s" in tipo:
        return "2_PTS", gam_jeom.get("label_last_10s", "Gam-jeom (2 points for opponent)")
    return "1_PT", gam_jeom.get("label", "Gam-jeom (1 point for opponent)")


def etiquetas_del_gam_jeom(gam_jeom: dict) -> tuple[str, str]:
    return puntos_del_gam_jeom("", gam_jeom)[1], puntos_del_gam_jeom("10 s", gam_jeom)[1]


class AnnotationFlowController(QObject):
    annotation_created = Signal(object)

    def __init__(
        self,
        video_manager,
        state_machine,
        window,
        annotation_panel,
        table_view,
        undo_stack,
        bout_info: dict[str, str],
        colors,
        config: TaxonomyConfig,
        video_path_callback,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._vm = video_manager
        self._sm = state_machine
        self._win = window
        self._ap = annotation_panel
        self._tv = table_view
        self._undo_stack = undo_stack
        self._bout_info = bout_info
        self._colors = colors
        self._config = config
        self._get_video_path = video_path_callback
        self._sport_id: str = catalogo.activo().id
        self.asalto_de = None
        self._fps: float = 30.0

        self._last_technique: Optional[Technique] = None
        self._last_level: str = ""
        self._last_score: str = ""
        self._pending_gam_jeom: str = ""

        self._sequence_counter: int = 0
        self._current_sequence_id: str = ""
        self._last_annotation_end: int = 0
        self._last_technique_name: str = ""

    @property
    def sequence_counter(self) -> int:
        return self._sequence_counter

    @property
    def current_sequence_id(self) -> str:
        return self._current_sequence_id

    @property
    def last_annotation_end(self) -> int:
        return self._last_annotation_end

    @property
    def last_technique_name(self) -> str:
        return self._last_technique_name

    def restore_sequence_state(
        self,
        sequence_counter: int = 0,
        current_sequence_id: str = "",
        last_annotation_end: int = 0,
        last_technique_name: str = "",
    ) -> None:
        self._sequence_counter = sequence_counter
        self._current_sequence_id = current_sequence_id
        self._last_annotation_end = last_annotation_end
        self._last_technique_name = last_technique_name

    def set_sport_id(self, sport_id: str) -> None:
        self._sport_id = sport_id


    def on_repeat_last_technique(self) -> None:
        if self._last_technique is None:
            from karlos_core.utils.i18n import I18n
            self._win.set_status_message(I18n().t("pro.sin_tecnica_anterior"))
            return

        sm = self._sm
        if not sm.can_select_technique():
            QMessageBox.warning(
                self._win, _t("dialog.falta_inicio_titulo"), self._teclas(_t("pro.marque_inicio"))
            )
            return

        technique = self._last_technique
        level = self._last_level
        score = self._last_score

        full_name = (
            f"{technique.name} {level}".strip()
            if level else technique.name
        )

        try:
            sm.select_technique(
                technique=full_name,
                level=level,
                score=score,
                category=technique.group,
                subcategory=technique.category,
            )
        except StateTransitionError as exc:
            self._win.set_status_message(str(exc))
            return

        self._win.set_pending_text(_t("stat.pendiente_fin", name=full_name))
        self._win.set_status_message(
            _t("stat.repetir", name=full_name,
               athlete=catalogo.etiqueta(self._ap.athlete))
        )
        self._ap.clear_notes()

    def _teclas(self, mensaje: str) -> str:
        traductor = getattr(self._win, "traducir_teclas", None)
        return traductor(mensaje) if traductor else mensaje

    def on_mark_start(self) -> None:
        vm = self._vm
        sm = self._sm

        if not vm.is_loaded:
            return

        if vm.fight_start is None:
            QMessageBox.warning(
                self._win,
                _t("dialog.falta_inicio_combate_titulo"),
                self._teclas(_t("dialog.falta_inicio_combate")),
            )
            return

        vm.mark_annotation_start()
        sm.reset()
        sm.mark_start(vm.current_frame)
        vp = self._win.video_panel
        vp.update_marks_label(vm.ann_start, vm.ann_end)
        self._win.set_pending_text("")
        self._win.set_status_message(
            _t("wf.start", frame=str(vm.ann_start))
        )

    def on_technique_clicked(self, technique: Technique) -> None:
        if technique.name == "Referee Stop":
            self._handle_referee_stop()
            return

        sm = self._sm
        if not sm.can_select_technique():
            QMessageBox.warning(
                self._win, _t("dialog.falta_inicio_titulo"), self._teclas(_t("pro.marque_inicio"))
            )
            return

        motivo_escrito = ""
        if technique.name == "Unidentifiable":
            elegido = self._pedir_motivo_no_identificable()
            if elegido is None:
                return
            motivo, motivo_escrito = elegido
            level, score = f"Reason: {motivo}", "NONE"
        elif technique.has_level:
            mode = "technique" if technique.group in ("DEFENSE", "TACTICS", "FOUL") else "full"
            scoring_engine = self._config.scoring_engine
            dlg = DetailPopup(
                tech_name=technique.name,
                has_level=True,
                athlete=self._ap.athlete,
                colors=self._colors,
                levels=self._config.levels,
                scoring_rules=self._config.scoring_rules,
                parent=self._win,
                mode=mode,
                levels_config=technique.levels_config,
                scoring_engine=scoring_engine,
            )
            if dlg.exec() != DetailPopup.Accepted:
                return
            level = dlg.level
            score = dlg.score
        else:
            level = ""
            score = "NONE"

        full_name = (
            f"{technique.name} {level}".strip()
            if level
            else technique.name
        )

        try:
            sm.select_technique(
                technique=full_name,
                level=level,
                score=score,
                category=technique.group,
                subcategory=technique.category,
            )
        except StateTransitionError as exc:
            self._win.set_status_message(str(exc))
            return

        self._last_technique = technique
        self._last_level = level
        self._last_score = score

        self._win.set_pending_text(_t("stat.pendiente_fin", name=full_name))
        self._win.set_status_message(
            _t("stat.tecnica_pendente", tecnica=full_name,
               atleta=catalogo.etiqueta(self._ap.athlete))
        )
        self._ap.clear_notes()
        if motivo_escrito:
            self._ap.set_notes(motivo_escrito)

    def _pedir_motivo_no_identificable(self):
        from PySide6.QtWidgets import QInputDialog
        from karlos_core.models.no_identificable import motivos_no_identificable
        opciones = motivos_no_identificable()
        from karlos_core.utils.i18n import I18n
        pregunta = I18n().t("pro.no_ident_pregunta")
        etiqueta, vale = QInputDialog.getItem(
            self._win, I18n().t("pro.no_ident_titulo"), pregunta,
            [e for e, _ in opciones], 0, False)
        if not vale or not etiqueta:
            return None
        motivo = dict(opciones).get(etiqueta)
        if motivo is None:
            return None
        texto = ""
        if motivo == "Other":
            texto, vale = QInputDialog.getText(
                self._win, I18n().t("pro.no_ident_titulo"), pregunta)
            texto = (texto or "").strip()
            if not vale or not texto:
                return None
        return motivo, texto

    def on_mark_end(self) -> None:
        vm = self._vm
        sm = self._sm

        if not vm.is_loaded:
            return

        vm.mark_annotation_end()

        if not sm.can_mark_end():
            self._win.set_status_message(
                _t("stat.fim_sem_tecnica", frame=str(vm.ann_end))
            )
            vm.clear_annotation_markers()
            return

        if vm.ann_start is None or vm.ann_end is None:
            return

        evento = bool(getattr(self, "evento", False))
        self.evento = False
        if vm.ann_start >= vm.ann_end and not (evento and vm.ann_start == vm.ann_end):
            QMessageBox.warning(
                self._win, _t("dialog.rango_invalido_titulo"),
                _t("dialog.rango_invalido"),
            )
            return

        dur = None if evento else ((vm.ann_end - vm.ann_start) / vm.fps if vm.fps > 0 else 0.0)
        fight_dur = vm.fight_duration_s()

        notes = self._ap.get_notes()
        video_path = self._get_video_path()
        video_filename = Path(video_path).name if video_path else ""

        current_round = int(self._bout_info.get("current_round", 1) or 1)
        if self.asalto_de is not None:
            current_round = self.asalto_de(vm.ann_start or vm.current_frame) or current_round

        tech_name = sm.pending_technique
        tech_level = sm.pending_level

        motivo_ni = ""
        parsed: dict = {}
        if not sm.is_referee_stop:
            if self._last_technique is not None:
                tech_name = self._last_technique.name
            parsed = parse_combined_level(tech_level)
            if parsed and "raw" not in parsed:
                tech_level = ""
            kb_stance = parsed.get("stance", "")
            kb_target = parsed.get("target", "")
            combat_level = parsed.get("level", "")
            combat_action = parsed.get("action", "")
            contacto = parsed.get("contact", "")
            sancion = parsed.get("sanction", "")
            motivo_ni = parsed.get("reason", "")
            if parsed.get("limb"):
                tech_level = parsed["limb"]
            if kb_target:
                tech_level = kb_target

            base_technique = ""
            if self._config.combinatorial_map and kb_stance:
                resolved = resolve_combat_action(
                    tech_name, kb_stance, self._config.combinatorial_map
                )
                if resolved != tech_name:
                    base_technique = tech_name
                    tech_name = resolved
            if combat_level:
                tech_level = combat_level

            from karlos_core.deporte import protocolo_de
            if tech_name == "Feint" and not tech_level and protocolo_de(catalogo.activo()) is None:
                QMessageBox.warning(
                    self._win, _t("dialog.falta_miembro_titulo"),
                    _t("dialog.falta_miembro"),
                )
                vm.clear_annotation_markers()
                return
        else:
            kb_stance = ""
            kb_target = ""
            combat_level = ""
            combat_action = ""
            contacto = ""
            sancion = parse_combined_level(tech_level).get("sanction", "")
            tech_level = ""
            base_technique = ""

        ashi_follow_up = ""
        if tech_name == "Ashi-barai" and tech_level:
            for segment in tech_level.split(" | "):
                if segment.startswith("Follow-up: "):
                    ashi_follow_up = segment[len("Follow-up: "):]
                    tech_level = tech_level.replace(f" | {segment}", "").replace(segment, "").strip()
                    break

        if not self._cumple_reglas(sm, vm, tech_name, tech_level, kb_stance):
            return

        sport_data = {
            k: v
            for k, v in {
                "base_technique": base_technique,
                "stance": kb_stance,
                "target": kb_target,
                "action_type": combat_action,
                "contact": contacto,
                "sanction": sancion,
                "reason": motivo_ni,
                "follow_up": ashi_follow_up,
            }.items()
            if v
        }
        from karlos_core.utils.merge_utils import guardar_respuestas_extra
        guardar_respuestas_extra(sport_data, parsed)

        annotation = Annotation(
            athlete=self._ap.athlete,
            category=sm.pending_category,
            subcategory=sm.pending_subcategory,
            technique=tech_name,
            level=tech_level,
            sport_specific_data=sport_data,
            score=sm.pending_score,
            f_start=vm.ann_start,
            f_end=vm.ann_end,
            duration_s=dur,
            round=current_round,
            fight_f_start=vm.fight_start,
            fight_f_end=vm.fight_end,
            fight_dur_s=fight_dur,
            active_play_s=self._compute_active_play(dur or 0.0),
            video_file=video_filename,
            notes=notes,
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
        self._ap.clear_notes()

        if self._pending_gam_jeom:
            tipo = self._pending_gam_jeom
            self._pending_gam_jeom = ""
            opponent = rival(self._ap.athlete)
            pts_code, pts_label = puntos_del_gam_jeom(tipo, self._config.gam_jeom)

            gam_annotation = Annotation(
                athlete=opponent,
                category="REFEREE STOP",
                subcategory="Gam-jeom",
                technique=pts_label,
                level="",
                score=pts_code,
                f_start=vm.ann_start or 0,
                f_end=vm.ann_end or 0,
                duration_s=dur,
                round=current_round,
                fight_f_start=vm.fight_start,
                fight_f_end=vm.fight_end,
                fight_dur_s=fight_dur,
                active_play_s=None,
                video_file=video_filename,
                notes=f"Auto: {pts_label}",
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
                AddAnnotationCommand(gam_annotation, self._tv)
            )
            self._win.set_status_message(
                _t("stat.gam_jeom", puntos=pts_code, atleta=catalogo.etiqueta(opponent))
            )

        try:
            sm.mark_end()
        except StateTransitionError:
            pass

        vm.clear_annotation_markers()
        vp = self._win.video_panel
        vp.update_marks_label(vm.ann_start, vm.ann_end)
        self._win.set_pending_text("")
        if dur is None:
            s_ = annotation.f_start / vm.fps if vm.fps > 0 else 0.0
            cola = f"(f{annotation.f_start} · {int(s_ // 60)}:{s_ % 60:04.1f})"
        else:
            cola = f"({dur:.2f}s)"
        self._win.set_status_message(
            f"#{len(self._tv.records)} "
            f"{annotation.technique} [{catalogo.etiqueta(annotation.athlete)}] "
            f"{cola}"
        )

        self.annotation_created.emit(annotation)


    def _cumple_reglas(self, sm, vm, tech_name: str, tech_level: str,
                       kb_stance: str) -> bool:
        from karlos_core.models import regras

        registros = list(self._tv.records)
        atleta = self._ap.athlete
        f0, f1 = int(vm.ann_start), int(vm.ann_end)
        categoria = sm.pending_category

        def cancelar(mensaje: str) -> bool:
            sm.reset()
            vm.clear_annotation_markers()
            self._win.video_panel.update_marks_label(vm.ann_start, vm.ann_end)
            self._win.set_pending_text("")
            self._win.set_status_message(mensaje)
            return False


        comprobar = getattr(catalogo.activo(), "comprobar_accion", None)
        if comprobar is not None:
            clave = comprobar(tech_name, kb_stance)
            if clave is not None:
                return cancelar(_t(clave))


        return True

    def _handle_referee_stop(self) -> None:
        vm = self._vm
        sm = self._sm

        if not vm.is_loaded:
            return

        if sm.state.value == sm.state.IDLE.value:
            vm.mark_annotation_start()
            sm.reset()
            sm.mark_start(vm.current_frame)
            vp = self._win.video_panel
            vp.update_marks_label(vm.ann_start, vm.ann_end)

        dlg = RefereeStopPopup(
            athlete=self._ap.athlete,
            colors=self._colors,
            stop_types=self._config.referee_stop_types,
            parent=self._win,
        )
        if dlg.exec() != RefereeStopPopup.Accepted or dlg.selected is None:
            sm.reset()
            vm.clear_annotation_markers()
            vp = self._win.video_panel
            vp.update_marks_label(vm.ann_start, vm.ann_end)
            self._win.set_pending_text("")
            from karlos_core.utils.i18n import I18n
            self._win.set_status_message(I18n().t("pro.parada_cancelada"))
            return

        if not self.preparar_parada(dlg.selected):
            sm.reset()
            vm.clear_annotation_markers()

    def preparar_parada(self, tipo: str, nivel: str = "") -> bool:
        sm = self._sm
        self._pending_gam_jeom = tipo if "Gam-jeom" in tipo else ""
        try:
            sm.select_referee_stop(tipo)
        except StateTransitionError as exc:
            self._win.set_status_message(str(exc))
            return False
        sm.pending_level = nivel

        self._win.set_pending_text(_t("stat.pendiente_fin", name=f"Referee Stop - {tipo}"))
        from karlos_core.utils.i18n import I18n
        self._win.set_status_message(I18n().t(
            "pro.parada_pendiente", tipo=tipo, atleta=catalogo.etiqueta(self._ap.athlete)))
        self._ap.clear_notes()
        return True


    def _compute_active_play(self, current_duration: float) -> Optional[float]:
        from karlos_core.utils.merge_utils import merge_referee_stop_intervals

        vm = self._vm
        if not vm.is_loaded or vm.fight_start is None:
            return None

        fps = self._fps if self._fps > 0 else (vm.fps if vm.fps > 0 else 30.0)
        elapsed = (vm.ann_end - vm.fight_start) / fps if vm.ann_end else 0.0

        stopped_before = merge_referee_stop_intervals(
            self._tv.records,
            fps,
            end_before=vm.ann_end,
        )

        return max(0.0, elapsed - stopped_before)
