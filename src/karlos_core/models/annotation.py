from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional


@dataclass
class Annotation:
    athlete: str
    category: str
    subcategory: str
    technique: str
    level: str = ""
    score: str = ""
    f_start: int = 0
    f_end: int = 0
    duration_s: Optional[float] = 0.0
    fight_f_start: int | None = None
    fight_f_end: int | None = None
    fight_dur_s: float | None = None
    active_play_s: float | None = None
    video_file: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    notes: str = ""
    status: str = "Ready"
    features: dict[str, Any] = field(default_factory=dict)
    bout_id: str = ""
    bout_event: str = ""
    bout_number: str = ""
    bout_round: str = ""
    athlete_a_name: str = ""
    athlete_a_origin: str = ""
    athlete_b_name: str = ""
    athlete_b_origin: str = ""
    weight_category: str = ""
    round: int = 0
    sport_specific_data: dict[str, Any] = field(default_factory=dict)

    @property
    def stance(self) -> str:
        return self.sport_specific_data.get("stance", "")

    @stance.setter
    def stance(self, value: str) -> None:
        if value:
            self.sport_specific_data["stance"] = value
        elif "stance" in self.sport_specific_data:
            del self.sport_specific_data["stance"]

    @property
    def target(self) -> str:
        return self.sport_specific_data.get("target", "")

    @target.setter
    def target(self, value: str) -> None:
        if value:
            self.sport_specific_data["target"] = value
        elif "target" in self.sport_specific_data:
            del self.sport_specific_data["target"]

    def to_csv_row(self, row_id: int, sequence_id: str = "") -> dict[str, Any]:
        from karlos_core import catalogo
        action_result = ("Scored" if catalogo.activo().reglamento.puntos(self.score) > 0
                         else "No_Score")

        if not sequence_id:
            sequence_id = self.sport_specific_data.get("sequence_id", "")

        row = {
            "Timestamp": self.timestamp,
            "Athlete": self.athlete,
            "Category": self.category,
            "Technique": self.technique,
            "Level": self.level,
            "Modifier": self.stance,
            "Score": self.score,
            "Sequence_ID": sequence_id,
            "Action_Result": action_result,
            "subcategory": self.subcategory,
            "target": self.target,
            "f_start": self.f_start,
            "f_end": self.f_end,
            "duration_s": self.duration_s,
            "notes": self.notes,
            "round": self.round,
            "bout_id": self.bout_id,
            "video_file": self.video_file,
            "id": row_id,
        }

        for key, value in self.sport_specific_data.items():
            column_name = f"Sport_{key}"
            row[column_name] = str(value) if value is not None else ""

        return row
