from __future__ import annotations

from pathlib import Path

import cv2
from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QDialog, QFileDialog, QMessageBox

from karlos_core.controllers.session_manager import SesionDeOtroDeporte, SessionManager
from karlos_core.models.state import FightSession
from karlos_core.utils.app_logging import get_logger
from karlos_core import catalogo, identidad
from karlos_core.utils.i18n import I18n
from karlos_core.views.bout_info_popup import BoutInfoPopup
from karlos_core.views.fight_end_popup import FightEndPopup

_log = get_logger("karlos_core.controllers.annotation_controller")


def nombre_del_deporte(deporte: str) -> str:
    if deporte in catalogo.registrados():
        return catalogo.paquete(deporte).nombre
    studio = getattr(identidad.en_marcha(), "studio", None)
    if studio is not None and getattr(studio, "id", None) == deporte:
        return studio.nombre
    return deporte


class SesionesMixin:
    def _avisar_otro_deporte(self, video: str, ofrecer: bool = False) -> bool:
        ruta = SessionManager.ruta_de_sesion(video)
        ajeno = SessionManager.deporte_ajeno(ruta)
        if ajeno is None:
            return False
        if ofrecer and self._ofrecer_su_protocolo(video, SessionManager.protocolo_de_ruta(ruta)):
            return True
        QMessageBox.information(
            self.window, self._i18n.t("sesion.otro_deporte_titulo"),
            self._i18n.t("sesion.otro_deporte", nome=Path(video).name,
                         deporte=nombre_del_deporte(ajeno)))
        return True

    def _ofrecer_su_protocolo(self, video: str, esquema: dict | None) -> bool:
        studio = getattr(identidad.en_marcha(), "studio", None)
        if not esquema or studio is None:
            return False
        try:
            p = studio.comprobar(esquema)
        except ValueError:
            QMessageBox.warning(
                self.window, self._i18n.t("sesion.otro_protocolo_titulo"),
                self._i18n.t("sesion.protocolo_ilegible", nome=Path(video).name))
            return True
        respuesta = QMessageBox.question(
            self.window, self._i18n.t("sesion.otro_protocolo_titulo"),
            self._i18n.t("sesion.otro_protocolo", nome=Path(video).name,
                         protocolo=f"{p['name']} v{p['version']}"),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        cambiar = getattr(self, "al_cambiar_de_deporte", None)
        if respuesta == QMessageBox.Yes and cambiar is not None:
            nuevo = cambiar(lambda: studio.activar(p))
            if nuevo is not None:
                nuevo._abrir_video_de_la_lista(video)
        return True

    def _abrir_video_de_la_lista(self, video: str) -> None:
        indice = next((i for i, s in enumerate(self.sessions) if s.video_path == video), None)
        if indice is None:
            self.sessions.append(FightSession(id=len(self.sessions) + 1, video_path=video,
                                              video_name=Path(video).name, status="Pending"))
            self.window.project_hub.set_sessions(self.sessions)
            indice = len(self.sessions) - 1
        self._on_session_selected(indice)

    def _puede_abrir(self, video: str) -> bool:
        if not video:
            return True
        if self._avisar_otro_deporte(video, ofrecer=True):
            return False
        ruta = SessionManager.ruta_de_sesion(video)
        if ruta is None or SessionManager.deporte_de_ruta(ruta) is not None:
            return True
        aceptadas = self.__dict__.setdefault("_sin_deporte_aceptadas", set())
        if str(ruta) in aceptadas or SessionManager._load_from_path(ruta) is None:
            return True
        respuesta = QMessageBox.question(
            self.window, self._i18n.t("sesion.sin_deporte_titulo"),
            self._i18n.t("sesion.sin_deporte", nome=Path(video).name,
                         deporte=catalogo.activo().nombre),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if respuesta != QMessageBox.Yes:
            return False
        aceptadas.add(str(ruta))
        return True

    def _borrar_anotaciones(self, fila: int,
                            conservar_paradas: bool | None = None) -> int:
        video = self._video_de_fila(fila)
        if not video:
            return 0
        if self._avisar_otro_deporte(video):
            return 0
        if fila == self.active_session_idx:
            QMessageBox.information(
                self.window, self._i18n.t("dialog.apagar_titulo"),
                self._i18n.t("dialog.apagar_feche"))
            return 0
        total, paradas = self._paradas_guardadas(video)
        if total == 0:
            QMessageBox.information(
                self.window, self._i18n.t("dialog.apagar_titulo"),
                self._i18n.t("dialog.apagar_nada", nome=Path(video).name))
            return 0
        if conservar_paradas is None:
            conservar_paradas = self._preguntar_borrado(
                total, paradas, self._i18n.t("dialog.apagar_titulo"),
                self._i18n.t("dialog.apagar_pregunta_video", n=str(total), nome=Path(video).name))
            if conservar_paradas is None:
                return 0
        quitadas = self.session_manager.borrar_anotaciones(
            video, bool(conservar_paradas))
        if 0 <= fila < len(self.sessions):
            self._refresh_session_from_disk(self.sessions[fila])
            self.window.project_hub.set_sessions(self.sessions)
        self.window.set_status_message(
            self._i18n.t("stat.apagadas_video", nome=Path(video).name, n=str(quitadas))
            + (self._i18n.t("stat.paradas_mantidas", n=str(paradas)) if conservar_paradas else ""))
        return quitadas

    def _on_analyze_other_status(self, target: str) -> None:
        self.window.set_status_message(I18n().t("pro.analisando_i", target=target))

    def _on_fight_end_handler(self) -> None:
        vm = self.video_manager
        if not vm.is_loaded: return
        if self._asaltos is not None:
            if not self.fight_controller.cerrar_asalto():
                return
            if self._asaltos.marcados < self._asaltos.total:
                return
        else:
            vm.set_fight_end()
        vp = self.window.video_panel
        vp.update_fight_label(vm.fight_start, vm.fight_end, vm.fps)
        dur = vm.fight_duration_s(); dur_str = f"{dur:.1f}s" if dur else "0s"
        self.window.set_status_message(I18n().t("pro.fim_luta", frame=str(vm.fight_end), dur=dur_str))
        if self._en_modo_fases():
            self._cerrar_fase_abierta(vm.fight_end)
            from karlos_core.tiempo_movimiento import fases_por_atleta
            if not fases_por_atleta():
                self._schedule_save()
                return
        try: self.window.annotation_panel.lock_athlete(False)
        except AttributeError: pass
        records = self.window.table_view.records
        aka_count = sum(1 for r in records if r.athlete == "AKA")
        ao_count = sum(1 for r in records if r.athlete == "AO")
        fc = self.fight_controller
        both_analyzed = getattr(fc, '_first_pass_complete', False) or (aka_count > 0 and ao_count > 0)
        if both_analyzed and 0 <= self.active_session_idx < len(self.sessions):
            session = self.sessions[self.active_session_idx]; session.annotations = list(records)
        current_athlete = self.window.annotation_panel.athlete
        nr = int(self._bout_info.get("num_rounds", 0) or 0)
        popup = FightEndPopup(
            fight_start=vm.fight_start, fight_end=vm.fight_end, duration=dur,
            aka_count=aka_count, ao_count=ao_count,
            aka_label=self._sport_meta.get("athlete_a_label", "Athlete A (AKA)"),
            ao_label=self._sport_meta.get("athlete_b_label", "Athlete B (AO)"),
            colors=self._colors, parent=self.window, current_athlete=current_athlete,
            num_rounds=nr,
        )
        popup.analyze_other_athlete_requested.connect(self._on_analyze_other_direct)
        popup.continue_current_requested.connect(self._on_continue_current_pass)
        popup.next_fight_requested.connect(self._on_next_fight)
        popup.finish_and_export_requested.connect(self._on_finish_and_export)
        popup.exec(); self._schedule_save()

    def _on_analyze_other_direct(self) -> None:
        from karlos_core.formato import PRIMERO, SEGUNDO
        current = self.window.annotation_panel.athlete
        target = SEGUNDO if current == PRIMERO else PRIMERO
        self.window.annotation_panel.set_athlete(target); self.window.annotation_panel.lock_athlete(False)
        self._bout_info["current_round"] = "1"; self._sync_round_label()
        self.video_manager.goto(0)
        vm = self.video_manager
        asaltos = getattr(self, "_asaltos", None)
        if asaltos is not None:
            vm.fight_start = asaltos.inicio_del_combate; vm.fight_end = asaltos.fin_del_combate
        elif not self._en_modo_fases():
            vm.fight_start = None; vm.fight_end = None
        vp = self.window.video_panel; vp.update_fight_label(vm.fight_start, vm.fight_end, vm.fps); vp.set_pass_label(0, "")
        if asaltos is not None and asaltos.marcados >= asaltos.total:
            self.window.set_status_message(I18n().t(
                "tm.otro_atleta_asaltos_hechos", target=catalogo.etiqueta(target), total=str(asaltos.total)))
        else:
            self.window.set_status_message(I18n().t("pro.analisando_f", target=catalogo.etiqueta(target)))
        self._update_timeline()

    def _on_next_fight(self) -> None:
        vm = self.video_manager; vm.fight_start = None; vm.fight_end = None; vm.goto(0)
        vp = self.window.video_panel; vp.update_fight_label(None, None, vm.fps); vp.set_pass_label(0, "")
        self.window.annotation_panel.set_athlete("AKA")
        self.window.set_status_message(I18n().t("pro.luta_nova"))
        self._sync_ui_to_state()

    def _on_continue_current_pass(self) -> None:
        vm = self.video_manager
        if not self._en_modo_fases():
            vm.fight_start = None; vm.fight_end = None
        vp = self.window.video_panel
        vp.update_fight_label(vm.fight_start, vm.fight_end, vm.fps); vp.set_pass_label(0, "")
        self.window.set_status_message("")

    def _on_back_to_hub(self) -> bool:
        if not self._save_session():
            return False
        if self._video_path:
            active = self.session_manager.get_active_round(self._video_path)
            eid = active["evaluator_id"] if active else "default"; occ = active["occasion"] if active else 1
            self.session_manager.release_lock(self._video_path, eid, occ)
        if 0 <= self.active_session_idx < len(self.sessions):
            session = self.sessions[self.active_session_idx]; session.annotations = list(self.window.table_view.records)
            if session.status != "Completed": session.status = "In Progress"
        for i, session in enumerate(self.sessions):
            if i != self.active_session_idx: self._refresh_session_from_disk(session)
        self.navigation.back_to_hub(sessions=self.sessions, active_session_idx=self.active_session_idx, annotation_panel=self.window.annotation_panel, table_view=self.window.table_view)
        self.active_session_idx = -1; self._video_path = None
        self._vaciar_deshacer()
        self.window.set_status_message("")
        return True

    def _on_load_folder_from_path(self, folder: str) -> None: self._load_sessions_from_folder(folder)
    def _on_load_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self.window, self._i18n.t("dialog.elegir_carpeta_videos"), "")
        if not folder: return
        self._load_sessions_from_folder(folder)

    def _validate_session_quality(self, session: FightSession) -> tuple[bool, list[str]]:
        reasons: list[str] = []; meta = session.bout_metadata or {}
        t = I18n().t; lados = [c.etiqueta for c in catalogo.activo().competidores][:2] + ["", ""]
        required_fields = {"athlete_a_name": f"{t('bout.athlete_name')} {lados[0]}".strip(), "athlete_b_name": f"{t('bout.athlete_name')} {lados[1]}".strip(), "weight_category": t("bout.weight_category"), "competition_name": t("bout.competition_name")}
        for key, label in required_fields.items():
            val = (meta.get(key) or "").strip()
            if not val or val in ("—", "N/A", ""): reasons.append(t("hub.calidad.falta", campo=label))
        fs = session.fight_start if hasattr(session, 'fight_start') else None
        fe = session.fight_end if hasattr(session, 'fight_end') else None
        if fs is None or fe is None: reasons.append(t("hub.calidad.marcas"))
        if session.annotations: reasons.extend(self._validate_annotations_schema(session.annotations))
        return len(reasons) == 0, reasons

    @staticmethod
    def _validate_annotations_schema(annotations: list) -> list[str]:
        import re; errors: list[str] = []; seq_pattern = re.compile(r"^SEQ_\d{3}$")
        for i, ann in enumerate(annotations):
            if ann.level and " | " in ann.level: errors.append(I18n().t("hub.calidad.nivel", n=str(i + 1), valor=ann.level))
            seq_id = (ann.sport_specific_data or {}).get("sequence_id", "")
            if seq_id and not seq_pattern.match(seq_id): errors.append(I18n().t("hub.calidad.secuencia", n=str(i + 1), valor=seq_id))
        return errors

    def _recargar_cuaderno(self) -> None:
        for session in self.sessions:
            session.annotations = []
            session.status = "Pending"
            session.asaltos = None
            session.fases = None
            session.bout_metadata = {}
            session.__dict__['_needs_review_reasons'] = []
            self._refresh_session_from_disk(session)
        self.window.project_hub.set_sessions(self.sessions)

    def _refresh_session_from_disk(self, session: FightSession) -> FightSession:
        from pathlib import Path as _Path
        active = self.session_manager.get_active_round(session.video_path)
        if active is None: return session
        self.session_manager.migrar_al_cuaderno(session.video_path, active["evaluator_id"], active["occasion"])
        session_path = self.session_manager._session_path(session.video_path, active["evaluator_id"], active["occasion"])
        if not session_path.exists():
            legacy = self.session_manager._old_session_path(session.video_path)
            if active["occasion"] != 1 or not legacy.exists() or SessionManager.cuaderno():
                return session
            session_path = legacy
        data = SessionManager._load_from_path(session_path)
        if data is None: return session
        session.__dict__['_deporte_ajeno'] = SessionManager.deporte_ajeno(session_path)
        if session.__dict__['_deporte_ajeno'] is not None:
            session.bout_metadata = {}
            session.annotations = []
            session.status = "Pending"
            session.asaltos = None
            session.fases = None
            session.__dict__['_needs_review_reasons'] = []
            return session
        session.bout_metadata = data.get("bout_info", {}) or {}
        session.annotations = [self.session_manager.annotation_from_dict(d) for d in data.get("annotations", [])]
        if hasattr(session, 'fight_start'): session.fight_start = data.get("fight_start")
        else: session.__dict__['fight_start'] = data.get("fight_start")
        if hasattr(session, 'fight_end'): session.fight_end = data.get("fight_end")
        else: session.__dict__['fight_end'] = data.get("fight_end")
        if data.get("concluido"): session.status = "Completed"
        elif session.annotations or data.get("fases"): session.status = "In Progress"
        else: session.status = "Pending"
        session.asaltos = data.get("asaltos_por_atleta") or data.get("asaltos") or None
        from karlos_core.tiempo_movimiento import quitar_fases_repetidas, separar_fases
        session.annotations = quitar_fases_repetidas(session.annotations)
        _acc, marcas = separar_fases(session.annotations)
        session.fases = marcas or data.get("fases") or None
        if session.annotations:
            is_clean, reasons = self._validate_session_quality(session)
            session.__dict__['_needs_review_reasons'] = reasons if (session.status == "Completed" and not is_clean) else []
        else: session.__dict__['_needs_review_reasons'] = []
        return session

    def _load_sessions_from_folder(self, folder: str) -> None:
        video_extensions = {".mp4", ".avi", ".mov", ".mkv"}; video_files: list[Path] = []; folder_path = Path(folder)
        for ext in video_extensions:
            video_files.extend(folder_path.rglob(f"*{ext}")); video_files.extend(folder_path.rglob(f"*{ext.upper()}"))
        video_files = sorted(set(video_files), key=lambda p: p.name)
        if not video_files: QMessageBox.information(self.window, self._i18n.t("dialog.no_videos"), self._i18n.t("stat.no_videos")); return
        self._folder_path = folder
        first_video = str(video_files[0]); self.session_manager.migrate_rounds(first_video)
        existing_paths = {s.video_path for s in self.sessions}; new_sessions: list[FightSession] = []; next_id = len(self.sessions) + 1
        for vp in video_files:
            vp_str = str(vp)
            if vp_str not in existing_paths:
                resolution = ""; fps = 0.0; duration_s = 0.0
                cap = cv2.VideoCapture(vp_str)
                if cap.isOpened():
                    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                    if w > 0 and h > 0: resolution = f"{w}x{h}"
                    fps = cap.get(cv2.CAP_PROP_FPS) or 0.0; frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                    if fps > 0: duration_s = frame_count / fps
                    cap.release()
                session = FightSession(id=next_id, video_path=vp_str, video_name=vp.name, status="Pending", resolution=resolution, fps=fps, duration_s=duration_s)
                new_sessions.append(session); next_id += 1
        self.sessions.extend(new_sessions)
        for session in self.sessions: self._refresh_session_from_disk(session)
        self.window.project_hub.set_sessions(self.sessions); self.window.project_hub.add_recent_folder(folder)
        self._update_round_selector()
        self.window.set_status_message(self._i18n.t("stat.loaded", total=str(len(video_files)), new=str(len(new_sessions)), all=str(len(self.sessions))))

    def _on_session_selected(self, idx: int) -> None:
        if idx < 0 or idx >= len(self.sessions): return
        if not self._puede_abrir(self.sessions[idx].video_path): return
        self.active_session_idx = idx; session = self.sessions[idx]; session.status = "In Progress"
        self.window.project_hub.set_sessions(self.sessions)
        self._bout_info = dict(session.bout_metadata or {}); self._video_path = session.video_path
        if self._save_timer is not None: self._save_timer.stop()
        if not self.video_manager.load(session.video_path):
            self._video_path = None
            QMessageBox.critical(self.window, self._i18n.t("dialog.load_error"), f"{self._i18n.t('dialog.load_error')}:\n{session.video_path}")
            session.status = "Pending"; self.window.project_hub.set_sessions(self.sessions); return
        self._vaciar_deshacer()
        session.fps = session.fps or self.video_manager.fps
        if session.annotations:
            self.window.table_view.clear_all()
            for ann in session.annotations: self.window.table_view.add_annotation(ann)
            self._update_live_stats()
        self._update_timeline(); self.navigation.show_annotator(); self._sync_corner_colors()
        self.window.set_status_message(self._i18n.t("stat.active_session", name=session.video_name))
        if not self._en_modo_pro():
            self._entrar_modo_asistido()

    def _on_delete_session(self, idx: int) -> None:
        if idx < 0 or idx >= len(self.sessions): return
        session = self.sessions[idx]; name = session.video_name or "—"
        reply = QMessageBox.question(self.window, self._i18n.t("dialog.quitar_titulo"), self._i18n.t("dialog.quitar_pregunta", nome=name), QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply != QMessageBox.Yes: return
        del self.sessions[idx]
        for i, s in enumerate(self.sessions): s.id = i + 1
        if self.active_session_idx == idx: self.active_session_idx = -1
        elif self.active_session_idx > idx: self.active_session_idx -= 1
        self.window.project_hub.set_sessions(self.sessions)
        self.window.set_status_message(self._i18n.t("stat.quitado_de_la_lista", nome=name))

    def _on_edit_bout_info_from_hub(self, idx: int) -> None:
        if not self.sessions: QMessageBox.information(self.window, self._i18n.t("dialog.no_sessions"), self._i18n.t("dialog.sin_carpeta")); return
        if idx < 0 or idx >= len(self.sessions): QMessageBox.warning(self.window, self._i18n.t("dialog.no_sessions"), self._i18n.t("dialog.fila_invalida")); return
        session = self.sessions[idx]; athlete_a = self._sport_meta.get("athlete_a_label", "Athlete A"); athlete_b = self._sport_meta.get("athlete_b_label", "Athlete B")
        popup = BoutInfoPopup(athlete_a_label=athlete_a, athlete_b_label=athlete_b, parent=self.window, existing_data=session.bout_metadata or {}, sport_id=self._sport_meta.get("id", catalogo.activo().id), anotaciones=len(getattr(session, "annotations", None) or []))
        if popup.exec() == BoutInfoPopup.Accepted:
            session.bout_metadata = dict(popup.bout_info)
            if idx == self.active_session_idx:
                self._bout_info = popup.bout_info
                self._ajustar_total_de_asaltos()
            self.window.project_hub.set_sessions(self.sessions); self.window.set_status_message(I18n().t("pro.dados_atualizados"))

    def _open_video(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self.window, self._i18n.t("dialog.abrir_video"), "", self._i18n.t("dialog.filtro_videos"))
        if not path: return
        if not self._puede_abrir(path): return
        if self._video_path and self.video_manager.is_loaded and not self._on_back_to_hub(): return
        self._abrir_video_de_la_lista(path)

    def _cargar_datos_de_fila(self, fila: int) -> None:
        video = self._video_de_fila(fila)
        if not video:
            return
        self._on_session_selected(fila)
        self._cargar_libro_combate()

    def _edit_bout_info(self) -> None:
        athlete_a = self._sport_meta.get("athlete_a_label", "Athlete A"); athlete_b = self._sport_meta.get("athlete_b_label", "Athlete B")
        popup = BoutInfoPopup(athlete_a_label=athlete_a, athlete_b_label=athlete_b, parent=self.window, existing_data=self._bout_info, sport_id=self._sport_meta.get("id", catalogo.activo().id), anotaciones=len(self.window.table_view.records))
        if popup.exec() == BoutInfoPopup.Accepted:
            self._bout_info = popup.bout_info
            if 0 <= self.active_session_idx < len(self.sessions): self.sessions[self.active_session_idx].bout_metadata = dict(self._bout_info)
            self._sync_corner_colors(); self.window.set_status_message(I18n().t("pro.dados_atualizados"))
            self._ajustar_total_de_asaltos()
            self._aplicar_analisis()

    def _ajustar_total_de_asaltos(self) -> None:
        if getattr(self, "_asaltos", None) is None:
            return
        from karlos_core.models.asaltos import Asaltos
        total = self._total_de_asaltos()

        def ajustar(a):
            if a is None or a.total == total:
                return a
            lista = a.a_lista()
            marcados = max((f["asalto"] for f in lista if f.get("inicio") is not None
                            or f.get("fin") is not None), default=0)
            return Asaltos.de_lista(lista, max(total, marcados))

        self._asaltos = ajustar(self._asaltos)
        dic = getattr(self, "_asaltos_por_atleta", None) or {}
        for k in list(dic):
            dic[k] = self._asaltos if k == getattr(self, "_atleta_de_asaltos", None) else ajustar(dic[k])
        self._enganchar_asaltos()
        self._update_timeline()
        self._schedule_save()

    def _schedule_save(self) -> None:
        if self._save_timer is not None: self._save_timer.stop()
        else: self._save_timer = QTimer(self); self._save_timer.setSingleShot(True); self._save_timer.timeout.connect(self._save_session)
        self._save_timer.start(2000)

    def _save_session(self) -> bool:
        if self._save_timer is not None: self._save_timer.stop()
        if not self._video_path: return True
        try:
            fc = self.foul_controller; eid = self._active_evaluator_id(); occ = self._active_occasion()
            self.session_manager.save_session(video_path=self._video_path, bout_info=self._bout_info, fight_start=self.video_manager.fight_start, fight_end=self.video_manager.fight_end, records=self.window.table_view.records, current_athlete=self.window.annotation_panel.athlete, current_pass=self.fight_controller.current_pass, sequence_counter=self.flow_controller.sequence_counter, current_sequence_id=self.flow_controller.current_sequence_id, last_annotation_end=self.flow_controller.last_annotation_end, last_technique_name=self.flow_controller.last_technique_name, aka_fouls=fc.aka_fouls, ao_fouls=fc.ao_fouls, evaluator_id=eid, occasion=occ,
                asaltos=(self._asaltos.a_lista() if self._asaltos is not None else None),
                asaltos_por_atleta=self._asaltos_a_guardar(),
                fases=self._fases_a_lista())
        except SesionDeOtroDeporte as exc:
            _log.error("Not saved: %s", exc)
            self.window.set_status_message(self._i18n.t(
                "sesion.otro_deporte", nome=exc.ruta.name, deporte=nombre_del_deporte(exc.deporte)))
            return False
        except OSError:
            _log.error("Autosave failed for %s", self._video_path, exc_info=True)
            self.window.set_status_message(self._i18n.t("stat.autosave_falhou"))
            return False
        return True

    def _vaciar_deshacer(self) -> None:
        previo, self._restoring_session = self._restoring_session, True
        try:
            self.undo_stack.clear()
        finally:
            self._restoring_session = previo

    def _on_undo_stack_changed(self, _idx: int) -> None:
        if self._restoring_session or self._doing_save: return
        if 0 <= self.active_session_idx < len(self.sessions): self.sessions[self.active_session_idx].annotations = list(self.window.table_view.records)
        self._sincronizar_fases()
        self._fijar_analisis()
        self.foul_controller.resincronizar()
        self._schedule_save(); self._update_timeline(); self._update_live_stats(); self._sync_ui_to_state()

    def _restore_session_from_active_round(self) -> None:
        if not self._video_path: return
        self._reponer_estado_de_pasada({})
        active = self.session_manager.get_active_round(self._video_path)
        if active is None: return
        self.session_manager.migrar_al_cuaderno(self._video_path, active["evaluator_id"], active["occasion"])
        session_path = self.session_manager._session_path(self._video_path, active["evaluator_id"], active["occasion"])
        if not session_path.exists():
            if active["occasion"] == 1:
                legacy = self.session_manager._old_session_path(self._video_path)
                if legacy.exists() and not SessionManager.cuaderno():
                    session_path = legacy
                else:
                    self.window.set_status_message(self._i18n.t("stat.new_session", label=active["label"])); return
            else:
                self.window.set_status_message(self._i18n.t("stat.new_session", label=active["label"])); return
        if not self._puede_abrir(self._video_path):
            self._video_path = None
            return
        self._restoring_session = True
        try:
            data = SessionManager._load_from_path(session_path)
            if data is None: return
            self._bout_info = data.get("bout_info", {})
            if (fs := data.get("fight_start")) is not None: self.video_manager.fight_start = fs
            if (fe := data.get("fight_end")) is not None: self.video_manager.fight_end = fe
            self._reponer_asaltos(data.get("asaltos"), data.get("asaltos_por_atleta"))
            for ann_dict in data.get("annotations", []): self.window.table_view.add_annotation(self.session_manager.annotation_from_dict(ann_dict))
            repetidas = self._quitar_fases_repetidas()
            self._reponer_fases(data.get("fases"))
            if repetidas:
                self._schedule_save()
            self._reponer_estado_de_pasada(data)
            if self.foul_controller.resincronizar():
                self._schedule_save()
            self._avisar_acciones_fuera_del_combate()
            if 0 <= self.active_session_idx < len(self.sessions):
                session = self.sessions[self.active_session_idx]; session.annotations = list(self.window.table_view.records); session.status = "In Progress"; session.bout_metadata = dict(self._bout_info)
            vm = self.video_manager; self.window.video_panel.update_fight_label(vm.fight_start, vm.fight_end, vm.fps)
            self.window.set_status_message(self._i18n.t(
                "stat.session_restored",
                n=str(len(self.window.table_view.records)),
                athlete=active["label"]))
            self._update_timeline()
            self._update_live_stats()
        finally: self._restoring_session = False

    def _reponer_estado_de_pasada(self, data: dict) -> None:
        current_pass = data.get("current_pass", 0)
        if not any(a.get("category") != "REFEREE STOP"
                   for a in data.get("annotations") or []):
            current_pass = 0
        if current_pass: self.fight_controller.restore_pass(current_pass)
        current_athlete = "AO" if current_pass >= 2 else data.get("current_athlete", "AKA")
        self.window.annotation_panel.set_athlete(current_athlete)
        self.flow_controller.restore_sequence_state(sequence_counter=data.get("sequence_counter", 0), current_sequence_id=data.get("current_sequence_id", ""), last_annotation_end=data.get("last_annotation_end", 0), last_technique_name=data.get("last_technique_name", ""))

    def _update_round_selector(self) -> None:
        first_video = next((s.video_path for s in self.sessions), None)
        if first_video is None: return
        rounds = self.session_manager.list_rounds(first_video)
        rounds_data = self.session_manager._load_rounds()
        active_idx = rounds_data.get("active_round_index", 0)
        self.window.project_hub.set_rounds(rounds, active_idx)

    def _on_round_changed(self, index: int) -> None:
        first_video = next((s.video_path for s in self.sessions), None)
        if first_video is None: return
        self.session_manager.set_active_round(first_video, index)
        self._recargar_cuaderno()
        active = self.session_manager.get_active_round(first_video)
        self.window.set_status_message(self._i18n.t("stat.passada_ativa", label=(active['label'] if active else self._i18n.t("stat.passada_desconhecida"))))

    def _on_new_round(self) -> None:
        from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel as QLbl, QSpinBox, QPushButton
        first_video = next((s.video_path for s in self.sessions), None)
        if first_video is None: return
        existing_rounds = self.session_manager.list_rounds(first_video)
        max_occ = max((r.get("occasion", 0) for r in existing_rounds), default=0)
        suggested = max_occ + 1

        dlg = QDialog(self.window)
        dlg.setWindowTitle(self._i18n.t("round.titulo"))
        dlg.setMinimumWidth(360)
        layout = QVBoxLayout(dlg); layout.setSpacing(14); layout.setContentsMargins(24, 20, 24, 24)
        title = QLbl(self._i18n.t("round.cabecalho")); title.setStyleSheet("font-size:18px;font-weight:700;color:#D5A021;")
        layout.addWidget(title)
        layout.addWidget(QLbl(self._i18n.t("round.existem", n=str(max_occ), m=str(suggested))))
        spin = QSpinBox(); spin.setMinimum(1); spin.setMaximum(999); spin.setValue(suggested); spin.setMinimumHeight(36)
        spin.setStyleSheet("font-size:16px;font-weight:600;padding:6px 12px;")
        layout.addWidget(spin)
        preview = QLbl(self._i18n.t("round.preview", n=str(suggested)))
        preview.setStyleSheet("font-size:15px;font-weight:600;color:#D5A021;padding:8px 0;")
        preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        spin.valueChanged.connect(lambda v: preview.setText(self._i18n.t("round.preview", n=str(v))))
        layout.addWidget(preview)
        btn_row = QHBoxLayout(); btn_row.addStretch()
        cancel = QPushButton(self._i18n.t("dialog.cancelar")); cancel.clicked.connect(dlg.reject)
        create = QPushButton(self._i18n.t("round.criar")); create.setDefault(True)
        create.setStyleSheet("QPushButton{padding:8px 20px;font-size:13px;font-weight:600;background:rgba(213,160,33,0.15);color:#D5A021;border:1px solid rgba(213,160,33,0.30);border-radius:6px;}QPushButton:hover{background:rgba(213,160,33,0.25);color:#FFF;}")
        create.clicked.connect(dlg.accept)
        btn_row.addWidget(cancel); btn_row.addWidget(create); layout.addLayout(btn_row)
        if dlg.exec() != QDialog.DialogCode.Accepted: return
        occ = spin.value()
        label = self._i18n.t("round.label", n=str(occ))
        antes = self.session_manager.get_active_round(first_video)
        self.session_manager.create_round(first_video, "default", occ, label)
        self._update_round_selector()
        self._releer_entradas(first_video, antes)
        self.window.set_status_message(self._i18n.t("stat.nova_passada", label=label))

    def _releer_entradas(self, video: str, antes: dict | None) -> None:
        if self.session_manager.get_active_round(video) != antes:
            self._recargar_cuaderno()
            return
        for session in self.sessions: self._refresh_session_from_disk(session)
        self.window.project_hub.set_sessions(self.sessions)

    def _on_manage_rounds(self) -> None:
        import qtawesome as qta
        from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel
        from karlos_core.views.componentes import apariencia, boton, hoja
        from karlos_core.views.theme import Palette
        first_video = next((s.video_path for s in self.sessions), None)
        if first_video is None: return
        rounds = self.session_manager.list_rounds(first_video)
        t = self._i18n.t
        if not rounds:
            QMessageBox.information(self.window, t("round.gestionar"), t("round.sin_pasadas"))
            return
        dlg = QDialog(self.window)
        dlg.setWindowTitle(t("round.gestionar"))
        dlg.setMinimumWidth(380)
        layout = QVBoxLayout(dlg)
        titulo = QLabel(t("round.gestionar"))
        apariencia(titulo, 'componentes_21')
        layout.addWidget(titulo)
        layout.addWidget(QLabel(t("round.gestionar_nota")))
        for i, r in enumerate(rounds):
            fila = QHBoxLayout()
            fila.addWidget(QLabel(r['label'])); fila.addStretch()
            quitar = boton('', 'icono')
            quitar.setIcon(qta.icon('ph.trash', color=Palette().danger))
            quitar.setFixedWidth(32)
            quitar.setToolTip(t("round.quitar"))
            quitar.clicked.connect(lambda _=False, idx=i: self._delete_round(idx, dlg))
            fila.addWidget(quitar)
            layout.addLayout(fila)
        pie = QHBoxLayout()
        cerrar = boton(t("dialog.cerrar")); cerrar.setDefault(True)
        cerrar.clicked.connect(dlg.accept)
        pie.addWidget(cerrar)
        layout.addLayout(pie)
        hoja(dlg, layout)
        dlg.exec()

    def _delete_round(self, idx: int, dlg: QDialog) -> None:
        first_video = next((s.video_path for s in self.sessions), None)
        if first_video is None: return
        rounds = self.session_manager.list_rounds(first_video)
        if idx >= len(rounds): return
        r = rounds[idx]
        reply = QMessageBox.question(self.window, self._i18n.t("round.quitar_titulo"), self._i18n.t("round.quitar_pregunta", label=r['label']), QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            antes = self.session_manager.get_active_round(first_video)
            self.session_manager.delete_round(first_video, idx)
            self._update_round_selector()
            self._releer_entradas(first_video, antes)
            dlg.accept()
