from typing import Any

from karlos_core.models.technique import (
    AppColors,
    RefereeStopType,
    ScoringEngine,
    ScoringRule,
    TaxonomyConfig,
    Technique,
    TechniqueCategory,
    VideoConfig,
)


def _parse_colors(raw: dict[str, Any]) -> AppColors:
    return AppColors(
        background=raw["background"],
        panel=raw["panel"],
        border=raw["border"],
        text=raw["text"],
        muted=raw["muted"],
        aka=raw["aka"],
        ao=raw["ao"],
        punch=raw["punch"],
        kick=raw["kick"],
        sweep=raw["sweep"],
        state=raw["state"],
        accent=raw["accent"],
        green=raw["green"],
        yellow=raw["yellow"],
    )


def _parse_scoring(raw: dict[str, Any]) -> list[ScoringRule]:
    rules: list[ScoringRule] = []
    for code, data in raw.items():
        rules.append(
            ScoringRule(
                code=code,
                points=data["points"],
                label=data["label"],
                color=data["color"],
                shortcut=data["shortcut"],
            )
        )
    return rules


def _parse_categories(raw_taxonomy: list[dict[str, Any]]) -> list[TechniqueCategory]:
    categories: list[TechniqueCategory] = []
    for group in raw_taxonomy:
        category_name: str = group["name"]
        group_name: str = group["category"]
        color: str = group["color"]

        techniques: list[Technique] = []
        for tech in group["techniques"]:
            techniques.append(
                Technique(
                    name=tech["name"],
                    abbr=tech["abbr"],
                    has_level=tech["has_level"],
                    category=category_name,
                    group=group_name,
                    color=color,
                    shortcut=tech["shortcut"],
                    levels_config=tech.get("levels_config"),
                )
            )

        categories.append(
            TechniqueCategory(
                name=category_name,
                group=group_name,
                color=color,
                techniques=techniques,
                trajectory=group.get("trajectory", ""),
                range=group.get("range", ""),
                scoring_rules=group.get("scoring_rules", {}),
            )
        )
    return categories


def _parse_techniques(raw_taxonomy: list[dict[str, Any]]) -> list[Technique]:
    techniques: list[Technique] = []
    for group in raw_taxonomy:
        category_name: str = group["name"]
        group_name: str = group["category"]
        color: str = group["color"]
        for tech in group["techniques"]:
            techniques.append(
                Technique(
                    name=tech["name"],
                    abbr=tech["abbr"],
                    has_level=tech["has_level"],
                    category=category_name,
                    group=group_name,
                    color=color,
                    shortcut=tech["shortcut"],
                    levels_config=tech.get("levels_config"),
                )
            )
    return techniques


def _parse_referee_stops(raw: list[dict[str, Any]]) -> list[RefereeStopType]:
    return [
        RefereeStopType(
            name=item["name"],
            abbr=item["abbr"],
            shortcut=item["shortcut"],
            color=item["color"],
        )
        for item in raw
    ]


def _parse_video(raw: dict[str, Any]) -> VideoConfig:
    return VideoConfig(
        speed_options=raw["speed_options"],
        speed_labels=raw["speed_labels"],
        default_speed_index=raw["default_speed_index"],
        wheel_step_small=raw["wheel_step_small"],
        wheel_step_medium=raw["wheel_step_medium"],
        wheel_step_large=raw["wheel_step_large"],
        wheel_threshold_small=raw["wheel_threshold_small"],
        wheel_threshold_medium=raw["wheel_threshold_medium"],
        wheel_threshold_large=raw["wheel_threshold_large"],
    )


def load_config(sport_id: str) -> tuple[TaxonomyConfig, dict[str, str]]:
    from karlos_core.config import SPORTS

    raw = SPORTS.get(sport_id)
    if raw is None:
        available = ", ".join(SPORTS.keys())
        raise ValueError(
            f"Unknown sport: '{sport_id}'. Available: {available}"
        )
    return load_config_from_dict(raw)


def load_config_from_dict(raw: dict[str, Any]) -> tuple[TaxonomyConfig, dict[str, str]]:
    sport_meta = dict(raw["sport"])

    categories = _parse_categories(raw["taxonomy"])

    techniques = _parse_techniques(raw["taxonomy"])

    auto_score_rules: dict[str, dict[str, str]] = {}
    for cat in raw.get("taxonomy", []):
        cat_scoring = cat.get("scoring_rules", {})
        if not cat_scoring:
            continue
        for tech in cat.get("techniques", []):
            tech_name = tech["name"]
            if tech_name not in auto_score_rules:
                auto_score_rules[tech_name] = {}
            for level_key, score_code in cat_scoring.items():
                auto_score_rules[tech_name][level_key] = score_code

    scoring_engine = ScoringEngine(
        auto_score_rules=auto_score_rules
    )

    config = TaxonomyConfig(
        colors=_parse_colors(raw["colors"]),
        levels=raw["levels"],
        scoring_rules=_parse_scoring(raw["scoring"]),
        categories=categories,
        techniques=techniques,
        referee_stop_types=_parse_referee_stops(raw["referee_stop_types"]),
        video=_parse_video(raw["video"]),
        athlete_a_label=sport_meta.get("athlete_a_label", "AKA"),
        athlete_b_label=sport_meta.get("athlete_b_label", "AO"),
        scoring_engine=scoring_engine,
        combinatorial_map=raw.get("combinatorial_map", {}),
        auto_score=raw.get("auto_score", {}),
    )
    return config, sport_meta

