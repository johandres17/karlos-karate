from dataclasses import dataclass, field
from typing import Any, Optional


def resolve_combat_action(
    base_technique: str,
    stance: str,
    combinatorial_map: dict[str, dict[str, str]],
) -> str:
    if not base_technique:
        return base_technique
    return combinatorial_map.get(base_technique, {}).get(stance, base_technique)


@dataclass(frozen=True)
class Technique:
    name: str
    abbr: str
    has_level: bool
    category: str
    group: str
    color: str
    shortcut: str
    levels_config: Optional[dict[str, list[str]]] = None


@dataclass(frozen=True)
class ScoringRule:
    code: str
    points: int
    label: str
    color: str
    shortcut: str


@dataclass(frozen=True)
class RefereeStopType:
    name: str
    abbr: str
    shortcut: str
    color: str


@dataclass(frozen=True)
class AppColors:
    background: str
    panel: str
    border: str
    text: str
    muted: str
    aka: str
    ao: str
    punch: str
    kick: str
    sweep: str
    state: str
    accent: str
    green: str
    yellow: str
    border_hover: str = "rgba(255,255,255,0.15)"


@dataclass(frozen=True)
class VideoConfig:
    speed_options: list[float]
    speed_labels: list[str]
    default_speed_index: int
    wheel_step_small: int
    wheel_step_medium: int
    wheel_step_large: int
    wheel_threshold_small: int
    wheel_threshold_medium: int
    wheel_threshold_large: int


@dataclass
class ScoringEngine:
    auto_score_rules: dict[str, dict[str, str]] = field(default_factory=dict)

    def calculate_score(
        self,
        technique_name: str,
        level: str,
        category: Optional["TechniqueCategory"] = None,
    ) -> str:
        if technique_name in self.auto_score_rules:
            level_map = self.auto_score_rules[technique_name]
            if level in level_map:
                return level_map[level]

        if category and category.scoring_rules:
            if level in category.scoring_rules:
                return category.scoring_rules[level]

        if category and category.trajectory:
            if category.trajectory == "spinning":
                return "6_PTS" if level == "Head" else "4_PTS"
            elif category.trajectory in ("circular", "linear"):
                return "3_PTS" if level == "Head" else "2_PTS"
            elif category.trajectory == "punch":
                return "1_PT" if level == "Trunk" else "NO_PT"

        return "NONE"


@dataclass(frozen=True)
class TechniqueCategory:
    name: str
    group: str
    color: str
    techniques: list[Technique]
    trajectory: str = ""
    range: str = ""
    scoring_rules: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class TaxonomyConfig:
    colors: AppColors
    levels: list[str]
    scoring_rules: list[ScoringRule]
    categories: list[TechniqueCategory]
    techniques: list[Technique]
    referee_stop_types: list[RefereeStopType]
    video: VideoConfig
    athlete_a_label: str = "AKA"
    athlete_b_label: str = "AO"
    scoring_engine: ScoringEngine = field(default_factory=ScoringEngine)
    combinatorial_map: dict[str, dict[str, str]] = field(default_factory=dict)
    auto_score: dict[str, dict[str, str]] = field(default_factory=dict)
    gam_jeom: dict[str, Any] = field(default_factory=dict)
