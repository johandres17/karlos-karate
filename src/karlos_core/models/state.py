from enum import Enum, auto
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional


@dataclass
class FightSession:
    id: int
    video_path: str
    video_name: str = ""
    status: str = "Pending"
    annotations: list[Any] = field(default_factory=list)
    resolution: str = ""
    fps: float = 0.0
    duration_s: float = 0.0
    bout_metadata: dict = field(default_factory=dict)
    asaltos: Optional[list] = None
    fases: Optional[list] = None

    def __post_init__(self) -> None:
        if not self.video_name and self.video_path:
            self.video_name = Path(self.video_path).name


class AnnotationState(Enum):
    IDLE = auto()
    STARTED = auto()
    TECHNIQUE_SELECTED = auto()


class StateTransitionError(Exception):
    def __init__(self, current: AnnotationState, attempted_action: str) -> None:
        self.current = current
        self.attempted_action = attempted_action
        super().__init__(
            f"Cannot perform '{attempted_action}' in state '{current.name}'."
        )


@dataclass
class AnnotationStateMachine:
    state: AnnotationState = AnnotationState.IDLE
    f_start: int = 0
    pending_technique: str = ""
    pending_level: str = ""
    pending_score: str = ""
    pending_category: str = ""
    pending_subcategory: str = ""
    pending_referee_stop_type: str = ""
    is_referee_stop: bool = False

    def mark_start(self, frame: int) -> None:
        self.state = AnnotationState.STARTED
        self.f_start = frame
        self._clear_pending()

    def select_technique(
        self,
        technique: str,
        level: str,
        score: str,
        category: str,
        subcategory: str,
    ) -> None:
        if self.state != AnnotationState.STARTED:
            raise StateTransitionError(self.state, "select_technique")
        self.state = AnnotationState.TECHNIQUE_SELECTED
        self.pending_technique = technique
        self.pending_level = level
        self.pending_score = score
        self.pending_category = category
        self.pending_subcategory = subcategory
        self.is_referee_stop = False

    def select_referee_stop(self, stop_type: str) -> None:
        if self.state != AnnotationState.STARTED:
            raise StateTransitionError(self.state, "select_referee_stop")
        self.state = AnnotationState.TECHNIQUE_SELECTED
        self.pending_referee_stop_type = stop_type
        self.pending_technique = f"Referee Stop - {stop_type}"
        self.pending_level = ""
        self.pending_score = ""
        self.pending_category = "REFEREE STOP"
        self.pending_subcategory = "REFEREE STOP"
        self.is_referee_stop = True

    def mark_end(self) -> None:
        if self.state != AnnotationState.TECHNIQUE_SELECTED:
            raise StateTransitionError(self.state, "mark_end")
        self.state = AnnotationState.IDLE
        self.f_start = 0
        self._clear_pending()

    def can_mark_start(self) -> bool:
        return self.state == AnnotationState.IDLE

    def can_select_technique(self) -> bool:
        return self.state == AnnotationState.STARTED

    def can_mark_end(self) -> bool:
        return self.state == AnnotationState.TECHNIQUE_SELECTED

    def reset(self) -> None:
        self.state = AnnotationState.IDLE
        self.f_start = 0
        self.pending_referee_stop_type = ""
        self.is_referee_stop = False
        self._clear_pending()

    def _clear_pending(self) -> None:
        self.pending_technique = ""
        self.pending_level = ""
        self.pending_score = ""
        self.pending_category = ""
        self.pending_subcategory = ""
        self.pending_referee_stop_type = ""
        self.is_referee_stop = False