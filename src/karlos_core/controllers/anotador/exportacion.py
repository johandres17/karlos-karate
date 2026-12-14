from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import QFileDialog, QMessageBox

from karlos_core.models.state import FightSession
from karlos_core.utils.app_logging import get_logger
from karlos_core.utils.merge_utils import migrate_legacy_combined_levels
from karlos_core import catalogo
from karlos_core.utils.i18n import I18n

_log = get_logger("karlos_core.controllers.annotation_controller")


class ExportacionMixin:
    def _on_finish_and_export(self) -> None:
        if not self._save_session():
            return
        if 0 <= self.active_session_idx < len(self.sessions):
            session = self.sessions[self.active_session_idx]; session.annotations = list(self.window.table_view.records); session.status = "Completed"
            self.session_manager.marcar_concluido(session.video_path, True)
        self.video_manager.stop(); self.video_manager.release(); self.state_machine.reset()
        self.window.table_view.clear_all(); self.window.annotation_panel.set_athlete("AKA"); self.window.annotation_panel.lock_athlete(False)
        self.window.video_panel.update_info_label(0, 0, 0.0)
        self.window.video_panel.update_fight_label(None, None, None); self.window.video_panel.update_marks_label(None, None)
        self._video_path = None
        self.window.project_hub.set_sessions(self.sessions); self.navigation.show_hub()
        self.window.set_status_message(self._i18n.t("stat.session_done"))


    def _marcas_del_video(self, session) -> tuple:
        video = getattr(session, "video_path", "") or ""
        if video and video == self._video_path:
            return self._asaltos_para_informe(), self._fases_a_lista()
        from karlos_core.tiempo_movimiento import separar_fases
        _acc, marcas = separar_fases(list(getattr(session, "annotations", []) or []))
        if marcas:
            return getattr(session, "asaltos", None), marcas
        if not video:
            return None, None
        try:
            active = self.session_manager.get_active_round(video)
            if active is None:
                return None, None
            ruta = self.session_manager._session_path(video, active["evaluator_id"], active["occasion"])
            data = self.session_manager._load_from_path(ruta) if ruta.exists() else None
        except (OSError, KeyError, TypeError):
            return None, None
        if not data:
            return None, None
        from karlos_core.tiempo_movimiento import asaltos_o_combate
        return (asaltos_o_combate(data.get("asaltos_por_atleta") or data.get("asaltos"),
                                  data.get("fight_start"), data.get("fight_end")),
                data.get("fases"))


    def _export_session(self, session, output_path, *, fight_start=None, fight_end=None, fight_duration=None):
        libro = catalogo.activo().salidas().libro_del_combate()
        migrated = migrate_legacy_combined_levels(list(session.annotations))
        if migrated:
            _log.info("Migrated %d legacy combined-level annotations before export", migrated)
        try:
            sesion = self._sesion_para_libro(session, fight_start, fight_end, fight_duration)
            try:
                wb = libro.crear([sesion])
            except ValueError as exc:
                if not libro.avisos(sesion):
                    raise
                respuesta = QMessageBox.question(self.window, self._i18n.t("dialog.export_force_title"),
                                                f"{exc}\n\n{self._i18n.t('dialog.export_force_question')}",
                                                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
                if respuesta != QMessageBox.Yes:
                    return False
                wb = libro.crear([sesion], force=True)
            wb.save(output_path)
            return True
        except PermissionError:
            QMessageBox.warning(self.window, self._i18n.t("dialog.export_failed"), self._i18n.t("dialog.export_file_locked"))
        except Exception as exc:
            QMessageBox.warning(self.window, self._i18n.t("dialog.export_failed"), str(exc))
        return False


    def _datos_con_analisis(self, session) -> dict:
        info = dict(session.bout_metadata or {})
        analisis = self._analisis_del_combate()
        if analisis != "complete":
            info["analysis"] = analisis
        else:
            info.pop("analysis", None)
        return info

    @staticmethod
    def _copia_migrada(session):
        import copy
        copia = copy.copy(session)
        copia.annotations = copy.deepcopy(list(session.annotations))
        migrate_legacy_combined_levels(copia.annotations)
        return copia

    def _sesion_para_libro(self, session, fight_start=None, fight_end=None, fight_duration=None):
        libro = catalogo.activo().salidas().libro_del_combate()
        data = self.session_manager.load_session(session.video_path) or {}
        actual = session.video_path == getattr(self, "_video_path", None)
        info = self._datos_con_analisis(session) if actual else dict(session.bout_metadata or data.get("bout_info") or {})
        evaluador = getattr(self, "_evaluator_id", "default") if actual else data.get("evaluator_id", "default")
        ocasion = getattr(self, "_occasion", 1) if actual else data.get("occasion", 1)
        if actual:
            por_atleta = self._asaltos_a_guardar() or {}
            asaltos = self._asaltos.a_lista() if getattr(self, "_asaltos", None) is not None else []
            fases = self._fases_a_lista()
        else:
            asaltos, por_atleta, fases = data.get("asaltos", []), data.get("asaltos_por_atleta", {}), data.get("fases")
        ajustes = catalogo.activo().tiempo_movimiento() or {}
        return libro.preparar(session.annotations, bout_info=info, video=session.video_path or session.video_name,
                              fps=session.fps if session.fps > 0 else 30.0,
                              fight_start=fight_start if fight_start is not None else data.get("fight_start"),
                              fight_end=fight_end if fight_end is not None else data.get("fight_end"),
                              fight_duration=fight_duration, evaluador=evaluador or "default", ocasion=ocasion or 1,
                              asaltos=asaltos, asaltos_por_atleta=por_atleta, fases=fases,
                              hueco_s=float(ajustes.get("gap_s", 2.0)),
                              passed_validation="No" if getattr(session, "_needs_review_reasons", None) else "Yes")


    def _on_export_selected(self, indices: list) -> None:
        if not indices: return
        sessions_to_export = [self.sessions[i] for i in indices if 0 <= i < len(self.sessions)]
        if not sessions_to_export: return
        folder = QFileDialog.getExistingDirectory(self.window, self._i18n.t("dialog.exportar_seleccion"), "")
        if not folder: return
        count = 0
        for session in sessions_to_export:
            if not session.annotations: continue
            name_base = Path(session.video_name).stem; export_path = Path(folder) / f"{name_base}_karlos.xlsx"
            fight_start: Optional[int] = None; fight_end: Optional[int] = None; fight_duration: Optional[float] = None
            session_data = self.session_manager.load_session(session.video_path)
            if session_data is not None:
                fight_start = session_data.get("fight_start"); fight_end = session_data.get("fight_end")
                if fight_start is not None and fight_end is not None:
                    fps = session.fps if session.fps > 0 else 30.0; fight_duration = abs(fight_end - fight_start) / fps
            if self._export_session(session, export_path, fight_start=fight_start, fight_end=fight_end, fight_duration=fight_duration): count += 1
        self.window.set_status_message(self._i18n.t("stat.batch_export", n=str(count), total=str(len(sessions_to_export)), folder=str(folder)))

    def _on_export_unified_dataset(self) -> None:
        if not self.sessions: QMessageBox.information(self.window, self._i18n.t("dialog.exportar_conjunto"), self._i18n.t("dialog.sin_carpeta")); return
        clean = []; needs_review = []
        for s in self.sessions:
            if not s.annotations: continue
            reasons = getattr(s, "_needs_review_reasons", None)
            if reasons: needs_review.append(s)
            else: clean.append(s)
        if not clean and not needs_review: QMessageBox.information(self.window, self._i18n.t("dialog.exportar_conjunto"), self._i18n.t("dialog.nada_que_exportar")); return
        sin_marcar = [s for s in clean + needs_review if s.status != "Completed"]
        if sin_marcar:
            aviso = I18n().t("dialog.export_nao_concluidos", n=str(len(sin_marcar)))
            resp = QMessageBox.question(self.window, self._i18n.t("dialog.exportar_conjunto"), aviso,
                                        QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
            if resp != QMessageBox.Yes: return
        include_needs_review = False
        if needs_review:
            msg = self._i18n.t("dialog.avisos_calidad", n=str(len(needs_review)))
            reply = QMessageBox.question(self.window, self._i18n.t("dialog.avisos_calidad_titulo"), msg, QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, QMessageBox.No)
            if reply == QMessageBox.Cancel: return
            include_needs_review = (reply == QMessageBox.Yes)
        sessions_to_export = clean[:]
        if include_needs_review: sessions_to_export.extend(needs_review)
        total_anns = sum(len(s.annotations) for s in sessions_to_export)
        msg = self._i18n.t("dialog.listo_para_exportar", n=str(len(sessions_to_export)), m=str(total_anns))
        proceed = QMessageBox.question(self.window, self._i18n.t("dialog.exportar_conjunto"), msg, QMessageBox.Ok | QMessageBox.Cancel)
        if proceed != QMessageBox.Ok: return
        from datetime import datetime; ts = datetime.now().strftime("%Y%m%d_%H%M%S"); default_name = f"KarlosDataset_{ts}"
        folder = QFileDialog.getExistingDirectory(self.window, self._i18n.t("dialog.elegir_carpeta_export"), "")
        if not folder: return
        base = str(Path(folder) / default_name)
        try:
            libro = catalogo.activo().salidas().libro_del_combate()
            sesiones = [ExportacionMixin._sesion_para_libro(self, ExportacionMixin._copia_migrada(session))
                        for session in sessions_to_export]
            xlsx_path = base + ".xlsx"
            libro.crear(sesiones, force=True).save(xlsx_path)
        except Exception as exc:
            QMessageBox.warning(self.window, self._i18n.t("dialog.export_failed"), str(exc))
            return
        QMessageBox.information(self.window, self._i18n.t("dialog.export_complete"), self._i18n.t("dialog.conjunto_exportado", xlsx=str(xlsx_path), n=str(len(sessions_to_export)), m=str(total_anns)))
        self.window.set_status_message(I18n().t("stat.conjunto_exportado", n=str(len(sessions_to_export)), m=str(total_anns)))


    def _export_xlsx(self) -> None:
        records = self.window.table_view.records
        if not records: QMessageBox.information(self.window, self._i18n.t("dialog.nothing_export"), self._i18n.t("dialog.nothing_export")); return
        aka = self._bout_info.get("athlete_a_name", "").strip(); ao = self._bout_info.get("athlete_b_name", "").strip()
        default_name = f"KarlosReport_{aka}_vs_{ao}.xlsx".replace(" ", "_") if aka and ao else f"KarlosReport_UnnamedBout_{__import__('datetime').datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        path, _ = QFileDialog.getSaveFileName(
            self.window, self._i18n.t("dialog.exportar_combate"), default_name, self._i18n.t("dialog.filtro_libro"))
        if not path: return
        if not path.lower().endswith(".xlsx"): path += ".xlsx"
        vm = self.video_manager
        session = FightSession(id=self.active_session_idx if self.active_session_idx >= 0 else 0, video_path=self._video_path or "", video_name=Path(self._video_path).name if self._video_path else "workspace_export", status="Completed", bout_metadata=dict(self._bout_info), annotations=list(records), fps=vm.fps)
        ok = self._export_session(session, path, fight_start=vm.fight_start, fight_end=vm.fight_end, fight_duration=vm.fight_duration_s())
        if not ok: return
        QMessageBox.information(
            self.window, self._i18n.t("dialog.exportado_titulo"),
            self._i18n.t("dialog.exportado_msg", nome=Path(path).name, n=str(len(records))))
        self.window.set_status_message(
            self._i18n.t("stat.exportado", nome=Path(path).name, n=str(len(records))))

    def _cargar_libro_combate(self, ruta=None) -> None:
        libro_combate = catalogo.activo().salidas().libro_del_combate()
        if not isinstance(ruta, str) or not ruta:
            ruta, _ = QFileDialog.getOpenFileName(
                self.window, self._i18n.t("dialog.cargar_combate"), "", self._i18n.t("dialog.filtro_libro"))
        if not ruta:
            return
        otro = getattr(libro_combate, "OtroProtocolo", None)
        try:
            cabecera, acciones = libro_combate.leer(ruta)
        except Exception as exc:
            if otro is not None and isinstance(exc, otro):
                self._libro_de_otro_protocolo(ruta, exc)
                return
            _log.warning("Could not read %s", ruta, exc_info=True)
            QMessageBox.warning(self.window, self._i18n.t("dialog.archivo_ilegible"),
                                f"{Path(ruta).name}\n\n{exc}")
            return
        if not acciones:
            QMessageBox.warning(self.window, self._i18n.t("dialog.sem_acoes_titulo"),
                                self._i18n.t("dialog.sem_acoes", nome=Path(ruta).name))
            return
        video = libro_combate.buscar_video(ruta, cabecera)
        if not video:
            nombre = cabecera.get("video", "")
            QMessageBox.information(
                self.window, self._i18n.t("dialog.onde_video_titulo"),
                self._i18n.t("dialog.onde_video", nome=nombre or self._i18n.t("dialog.um_video")))
            video, _ = QFileDialog.getOpenFileName(
                self.window, self._i18n.t("dialog.video_do_combate"), "",
                self._i18n.t("dialog.filtro_video"))
            if not video:
                return
        pasada = (cabecera["evaluator_id"], cabecera["occasion"])
        activa = self.session_manager.get_active_round(video)
        otra_pasada = None not in pasada and (
            activa is None or pasada != (activa["evaluator_id"], activa["occasion"]))
        if self._video_path != video:
            if not self._puede_abrir(video):
                return
            if not self._save_session():
                return
            vm = self.video_manager
            previo = (self._video_path, vm.fight_start, vm.fight_end, vm.current_frame)
            indice_previo = self.active_session_idx
            self.active_session_idx = self._indice_del_video(video)
            self._video_path = video
            self.window.table_view.clear_all()
            if not vm.load(video):
                self.active_session_idx = indice_previo
                self._volver_al_video_previo(*previo)
                QMessageBox.critical(
                    self.window, self._i18n.t("dialog.nao_abre_titulo"), video)
                self.window.set_status_message(
                    self._i18n.t("stat.libro_sin_video", nome=Path(ruta).name))
                return
            if self.active_session_idx < 0:
                self.sessions.append(FightSession(id=len(self.sessions) + 1, video_path=video,
                                                  video_name=Path(video).name, status="Pending", fps=vm.fps))
                self.active_session_idx = len(self.sessions) - 1
                self.window.project_hub.set_sessions(self.sessions)
        elif otra_pasada and not self._save_session():
            return
        if otra_pasada:
            indice = self.session_manager.create_round(video, pasada[0], pasada[1], "")
            self._update_round_selector()
            self._on_round_changed(indice)
            self.fight_controller.reiniciar()
            self._reponer_estado_de_pasada(self.session_manager._load_from_path(
                self.session_manager.ruta_de_sesion(video)) or {})
        self._vaciar_deshacer()
        self._bout_info = dict(cabecera["bout_info"])
        vm = self.video_manager
        vm._fps = cabecera["fps"]
        vm.fight_start, vm.fight_end = cabecera["fight_start"], cabecera["fight_end"]
        from karlos_core.models.asaltos import Asaltos
        self._asaltos = Asaltos.de_lista(cabecera["asaltos"], total=max(1, len(cabecera["asaltos"])))
        self._asaltos_por_atleta = {k: Asaltos.de_lista(v, total=max(1, len(v))) for k, v in cabecera["asaltos_por_atleta"].items()}
        self._asaltos_del_combate = self._asaltos
        self._atleta_de_asaltos = None
        self._evaluator_id, self._occasion = cabecera["evaluator_id"], cabecera["occasion"]
        self.window.table_view.clear_all()
        for a in acciones:
            self.window.table_view.add_annotation(a)
        self._sincronizar_fases()
        self._fijar_analisis()
        self._update_live_stats()
        if 0 <= self.active_session_idx < len(self.sessions):
            ses = self.sessions[self.active_session_idx]
            ses.annotations = list(acciones)
            ses.bout_metadata = dict(self._bout_info)
        self._save_session()
        self._update_timeline()
        self._sync_corner_colors()
        self.window.set_status_message(
            self._i18n.t("stat.carregado", nome=Path(ruta).name, n=str(len(acciones)),
                         video=Path(video).name))

    def _libro_de_otro_protocolo(self, ruta: str, exc) -> None:
        from karlos_core import identidad
        studio = getattr(identidad.en_marcha(), "studio", None)
        esquema = exc.protocolo if studio is not None else None
        nombre = f"{exc.nombre} v{exc.version}"
        if esquema is None:
            QMessageBox.warning(self.window, self._i18n.t("sesion.otro_protocolo_titulo"), str(exc))
            return
        respuesta = QMessageBox.question(
            self.window, self._i18n.t("sesion.otro_protocolo_titulo"),
            self._i18n.t("libro.abrir_con_protocolo", nome=Path(ruta).name, protocolo=nombre),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        cambiar = getattr(self, "al_cambiar_de_deporte", None)
        if respuesta != QMessageBox.Yes or cambiar is None:
            return
        try:
            instalado = studio.instalar(esquema)
        except ValueError:
            QMessageBox.warning(
                self.window, self._i18n.t("sesion.otro_protocolo_titulo"),
                self._i18n.t("sesion.protocolo_ilegible", nome=Path(ruta).name))
            return
        nuevo = cambiar(lambda: studio.activar(instalado))
        if nuevo is not None:
            nuevo._cargar_libro_combate(ruta)

    def _indice_del_video(self, video: str) -> int:
        destino = Path(video).resolve()
        return next((i for i, s in enumerate(self.sessions)
                     if s.video_path and Path(s.video_path).resolve() == destino), -1)

    def _volver_al_video_previo(self, video, inicio, fin, fotograma) -> None:
        self._video_path = video
        vm = self.video_manager
        if not video or not vm.load(video):
            self._video_path, self.active_session_idx = None, -1
            return
        vm.fight_start, vm.fight_end = inicio, fin
        vm.goto(fotograma)

