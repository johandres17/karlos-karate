from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from karlos_core.formato import PRIMERO

if TYPE_CHECKING:
    from karlos_core.controllers.video_manager import VideoManager
    from karlos_core.models.state import AnnotationStateMachine, FightSession
    from karlos_core.views.annotation_panel import AnnotationPanelView
    from karlos_core.views.annotations_table import AnnotationsTableView
    from karlos_core.views.main_window import MainWindow
    from karlos_core.views.project_hub import ProjectHubView
    from karlos_core.views.video_panel import VideoPanelView


class NavigationController:
    def __init__(
        self,
        window: MainWindow,
        video_manager: VideoManager,
        state_machine: AnnotationStateMachine,
    ) -> None:
        self._win = window
        self._video = video_manager
        self._sm = state_machine


    def show_hub(self) -> None:
        self._win.tech_dock.hide()
        self._win._log_splitter.setVisible(False)
        self._win.navigate_to_hub()

    def show_annotator(self) -> None:
        self._win.tech_dock.show()
        self._win._log_splitter.setVisible(True)
        self._win.navigate_to_workspace()
        vm = self._video
        self._win.video_panel.update_fight_label(vm.fight_start, vm.fight_end, vm.fps)
        self._win.video_panel.update_marks_label(vm.ann_start, vm.ann_end)
        print(f"[DEBUG] show_annotator: fight_start={vm.fight_start}, fight_end={vm.fight_end}")

    def show_report(self) -> None:
        self._win.tech_dock.hide()
        self._win._log_splitter.setVisible(False)
        self._win.navigate_to_report()


    def back_to_hub(
        self,
        sessions: list[FightSession],
        active_session_idx: int,
        annotation_panel: AnnotationPanelView,
        table_view: AnnotationsTableView,
    ) -> None:
        self._video.stop()
        self._video.release()
        self._sm.reset()
        table_view.clear_all()
        annotation_panel.set_athlete(PRIMERO)
        try:
            annotation_panel.lock_athlete(False)
        except AttributeError:
            pass
        self._win.video_panel.update_info_label(0, 0, 0.0)
        self._win.video_panel.update_fight_label(None, None, None)
        self._win.video_panel.update_marks_label(None, None)
        self._win.project_hub.set_sessions(sessions)
        self.show_hub()
