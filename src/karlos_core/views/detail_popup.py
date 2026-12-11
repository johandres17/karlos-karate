from __future__ import annotations

from karlos_core.views.componentes import apariencia

from typing import Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from karlos_core.models.technique import AppColors, ScoringEngine, ScoringRule
from karlos_core.views.theme import Palette
from karlos_core.views.componentes import hoja, poner_tecla
from karlos_core.views.animaciones import aparecer


def _build_detail_popup_qss(p: Palette) -> str:
    return f"""
QDialog {{ background-color: {p.bg_alt}; }}

QLabel {{
    color: {p.text_secondary};
    font-size:{Palette().size_meta}px;
    font-weight: 600;
    letter-spacing: {Palette().medida_1}px;
    background: transparent;
    border: none;
}}

QLabel#popup_header {{
    font-size:{Palette().size_title}px;
    font-weight: 700;
    letter-spacing: {Palette().medida_0}px;
}}

QLabel#hint_label {{
    color: {p.border_hover};
    font-size:{Palette().size_micro}px;
    font-weight: 500;
    letter-spacing: {Palette().medida_0}px;
    font-style: italic;
}}

QPushButton {{
    background-color: {p.surface_2}; color: {p.text_secondary};
    border: {Palette().medida_1}px solid {p.border_default}; border-radius:{Palette().radius_control}px;
    padding: {Palette().medida_10}px {Palette().space_12}px {Palette().medida_10}px {Palette().medida_40}px; font-weight: bold; font-size:{Palette().size_body}px;
}}
QPushButton:hover {{ background-color: {p.surface_3}; color: {p.text_bright}; border-color: {p.border_hover}; }}
QPushButton:checked {{ background-color: {p.accent_soft}; color: {p.accent}; border-color: {p.waza_fg}; }}

QPushButton#score_ippon {{ background-color: {p.ippon_bg}; color: {p.ippon_fg}; border: {Palette().medida_1}px solid {p.ippon_fg}; }}
QPushButton#score_ippon:hover {{ background-color: {p.ippon_fg}; color: {p.bg_alt}; }}
QPushButton#score_ippon:checked {{ background-color: {p.ippon_fg}; color: {p.bg_alt}; border: {Palette().medida_1}px solid {p.ippon_glow}; }}

QPushButton#score_waza {{ background-color: {p.ao_dim}; color: {p.waza_fg}; border: {Palette().medida_1}px solid {p.waza_fg}; }}
QPushButton#score_waza:hover {{ background-color: {p.waza_fg}; color: {p.bg_alt}; }}
QPushButton#score_waza:checked {{ background-color: {p.waza_fg}; color: {p.bg_alt}; border: {Palette().medida_1}px solid {p.waza_glow}; }}

QPushButton#score_yuko {{ background-color: {p.yuko_bg}; color: {p.text_bright}; border: {Palette().medida_1}px solid {p.text_disabled}; }}
QPushButton#score_yuko:hover {{ background-color: {p.text_secondary}; color: {p.bg_alt}; }}
QPushButton#score_yuko:checked {{ background-color: {p.text_secondary}; color: {p.bg_alt}; border: {Palette().medida_1}px solid {p.border_checked_glow}; }}

QPushButton#score_none {{ background-color: {p.bg_alt}; color: {p.border_hover}; border: {Palette().medida_1}px dashed {p.border_default}; }}
QPushButton#score_none:hover {{ border: {Palette().medida_1}px solid {p.text_disabled}; color: {p.text_bright}; }}
QPushButton#score_none:checked {{ background-color: {p.border_default}; color: {p.text_bright}; border: {Palette().medida_1}px solid {p.text_disabled}; }}

QPushButton#score_foul {{ background-color: {p.surface_1}; color: {p.aka}; border: {Palette().medida_1}px solid {p.aka}; }}
QPushButton#score_foul:hover {{ background-color: {p.surface_1}; color: {p.aka}; }}
QPushButton#score_foul:checked {{ background-color: {p.surface_1}; color: {p.aka}; border: {Palette().medida_1}px solid {p.aka_light}; }}

QPushButton#score_generic {{ background-color: {p.yuko_bg}; color: {p.text_bright}; border: {Palette().medida_1}px solid {p.text_disabled}; }}
QPushButton#score_generic:hover {{ background-color: {p.text_secondary}; color: {p.bg_alt}; }}
QPushButton#score_generic:checked {{ background-color: {p.text_secondary}; color: {p.bg_alt}; border: {Palette().medida_1}px solid {p.border_checked_glow}; }}

QPushButton#confirm_btn {{
    background-color: {p.accent}; color: {p.text_on_accent};
    border: {Palette().medida_1}px solid {p.accent}; border-radius:{Palette().radius_control}px;
    padding: {Palette().medida_10}px {Palette().space_16}px; font-weight: bold; font-size:{Palette().size_body}px;
}}
QPushButton#confirm_btn:hover {{ background-color: {p.accent_hover}; border-color: {p.accent_hover}; }}
"""

_SCORE_OBJECT_NAMES: dict[str, str] = {
    "IPPON": "score_ippon",
    "WAZA": "score_waza",
    "YUKO": "score_yuko",
    "NONE": "score_none",
    "NO_PT": "score_none",
    "FOUL": "score_foul",
}


class DetailPopup(QDialog):
    def __init__(
        self,
        tech_name: str,
        has_level: bool,
        athlete: str,
        colors: AppColors,
        levels: list[str],
        scoring_rules: list[ScoringRule],
        parent: Optional[QDialog] = None,
        mode: str = "full",
        athlete_a_label: str = "AKA",
        athlete_b_label: str = "AO",
        levels_config: Optional[dict[str, list[str]]] = None,
        scoring_engine: Optional[ScoringEngine] = None,
    ) -> None:
        super().__init__(parent)
        aparecer(self)
        from karlos_core.utils.i18n import I18n
        self._i18n = I18n()
        self.setWindowTitle(f"{self._i18n.t('bout.title')} — {tech_name}")
        self.setMinimumWidth(Palette().medida_400)
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)
        self._colors = colors
        self._tech_name = tech_name
        self._levels = levels
        self._levels_config = levels_config
        self._scoring_rules = scoring_rules
        self._scoring_engine = scoring_engine
        self._athlete_a_label = athlete_a_label
        self._athlete_b_label = athlete_b_label
        self.level: str = ""
        self.score: str = "NONE"
        self._mode = mode
        self._lv_btns: dict[str, QPushButton] = {}
        self._lv_group: Optional[QButtonGroup] = None
        self._multi_selections: dict[str, str] = {}
        self._multi_btns: dict[str, dict[str, QPushButton]] = {}
        self._multi_groups: dict[str, QButtonGroup] = {}
        self._sc_btns: dict[str, QPushButton] = {}
        self._sc_group: Optional[QButtonGroup] = None
        self._hint_label: Optional[QLabel] = None

        self._p = Palette.from_config(colors)
        self.setStyleSheet(_build_detail_popup_qss(self._p))

        self._build(tech_name, has_level, athlete)


    def _build(self, tech: str, has_level: bool, athlete: str) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(Palette().space_12)
        root.setContentsMargins(Palette().space_24, Palette().space_24, Palette().space_24, Palette().space_24)

        color = self._colors.aka if athlete == "AKA" else self._colors.ao
        athlete_label = (
            self._athlete_a_label if athlete == "AKA"
            else self._athlete_b_label
        )
        hdr = QLabel(f"{athlete_label} — {tech}")
        hdr.setObjectName("popup_header")
        hdr.setStyleSheet(
            f"color:{color};font-size:{Palette().size_title}px;font-weight:700;"
            "background:transparent;border:none;"
        )
        root.addWidget(hdr)

        show_level = self._mode in ("full", "technique")
        show_score = self._mode in ("full", "score")

        if show_level and has_level:
            if self._levels_config:
                self._build_multi_level_section(root)
            else:
                self._build_level_section(root)

        if show_score:
            self._build_score_section(root)

        if self._mode == "full":
            self._hint_label = QLabel(self._i18n.t("detail.pista"))
            self._hint_label.setObjectName("hint_label")
            self._hint_label.setAlignment(Qt.AlignCenter)
            root.addWidget(self._hint_label)

        if self._mode != "full":
            ok_btn = QPushButton(self._i18n.t("detail.confirm"))
            ok_btn.setObjectName("confirm_btn")
            ok_btn.setDefault(True)
            ok_btn.clicked.connect(self.accept)
            root.addWidget(ok_btn)

        hoja(self, root, pie=self._mode != "full")

    def _build_level_section(self, root: QVBoxLayout) -> None:
        root.addWidget(QLabel(self._i18n.t("detail.target_level").upper()))
        lv_row = QHBoxLayout()
        lv_row.setSpacing(Palette().space_8)
        self._lv_group = QButtonGroup(self)
        self._lv_group.setExclusive(True)
        for lv in self._levels:
            btn = QPushButton(lv)
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _, v=lv: self._pick_level(v))
            lv_row.addWidget(btn)
            self._lv_group.addButton(btn)
            self._lv_btns[lv] = btn
        root.addLayout(lv_row)
        self._pick_level(self._levels[0])

        QShortcut(QKeySequence("J"), self).activated.connect(
            lambda: self._pick_level("Jodan")
        )
        QShortcut(QKeySequence("C"), self).activated.connect(
            lambda: self._pick_level("Chudan")
        )

    def _build_score_section(self, root: QVBoxLayout) -> None:
        root.addWidget(QLabel(self._i18n.t("detail.scoring_outcome").upper()))
        self._sc_group = QButtonGroup(self)
        self._sc_group.setExclusive(True)
        for rule in self._scoring_rules:
            import re
            btn = QPushButton(re.sub(r"\s*\[[^\]]+\]$", "", rule.label))
            poner_tecla(btn, rule.shortcut)
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setObjectName(
                _SCORE_OBJECT_NAMES.get(rule.code, "score_generic")
            )
            btn.clicked.connect(
                lambda _, v=rule.code: self.on_score_selected(v)
            )
            root.addWidget(btn)
            self._sc_group.addButton(btn)
            self._sc_btns[rule.code] = btn

            sh = QShortcut(QKeySequence(rule.shortcut), self)
            sh.activated.connect(
                lambda v=rule.code: self.on_score_selected(v)
            )


    def _pick_level(self, value: str) -> None:
        self.level = value
        for lv, btn in self._lv_btns.items():
            btn.setChecked(lv == value)
        if self._mode == "technique":
            self.accept()

    def on_score_selected(self, score_value: str) -> None:
        if self._mode == "full" and not self._required_selections_complete():
            btn = self._sc_btns.get(score_value)
            if btn is not None:
                self._sc_group.setExclusive(False)
                btn.setChecked(False)
                self._sc_group.setExclusive(True)
            self._flash_hint_warning()
            return

        self.score = score_value
        for code, btn in self._sc_btns.items():
            btn.setChecked(code == score_value)

        if self._mode in ("full", "score"):
            self.accept()

    def _set_score_visual(self, score_value: str) -> None:
        self.score = score_value
        for code, btn in self._sc_btns.items():
            btn.setChecked(code == score_value)

    def _required_selections_complete(self) -> bool:
        if self._levels_config:
            return all(
                dim in self._multi_selections and self._multi_selections[dim]
                for dim in self._levels_config
            )
        return True

    def _flash_hint_warning(self) -> None:
        if self._hint_label is None:
            return
        missing = [
            dim for dim in (self._levels_config or {})
            if dim not in self._multi_selections
        ]
        warn_text = (
            self._i18n.t("detail.falta", faltan=", ".join(missing)) if missing
            else self._i18n.t("detail.falta_todo")
        )
        self._hint_label.setText(warn_text)
        self._hint_label.setStyleSheet(
            f"color:{self._p.aka};font-size:{Palette().size_meta}px;font-weight:700;"
            "background:transparent;border:none;"
        )
        QTimer.singleShot(1800, self._reset_hint)

    def _reset_hint(self) -> None:
        if self._hint_label is None:
            return
        self._hint_label.setText(self._i18n.t("detail.pista"))
        apariencia(self._hint_label, 'detail_popup_23')
        self._hint_label.setObjectName("hint_label")
        self._hint_label.style().unpolish(self._hint_label)
        self._hint_label.style().polish(self._hint_label)


    def _build_multi_level_section(self, root: QVBoxLayout) -> None:
        if not self._levels_config:
            return

        for label, options in self._levels_config.items():
            section_label = QLabel(f"{label.upper()}")
            root.addWidget(section_label)

            row = QGridLayout()
            row.setSpacing(Palette().space_8)
            columnas = len(options) if len(options) <= 4 else (
                2 if max(len(o) for o in options) > 12 else 4)
            self._multi_btns[label] = {}

            group = QButtonGroup(self)
            group.setExclusive(True)
            self._multi_groups[label] = group

            first = True
            for i, opt in enumerate(options):
                btn = QPushButton(opt)
                btn.setCheckable(True)
                btn.setCursor(Qt.PointingHandCursor)
                btn.clicked.connect(
                    lambda _, l=label, o=opt: self._pick_multi(l, o)
                )
                row.addWidget(btn, i // columnas, i % columnas)
                group.addButton(btn)
                self._multi_btns[label][opt] = btn

                if first:
                    btn.setChecked(True)
                    self._multi_selections[label] = opt
                    first = False

            root.addLayout(row)

        self._sync_level_string()

    def _sync_level_string(self) -> None:
        parts = [
            f"{dim}: {self._multi_selections[dim]}"
            for dim in self._multi_selections
        ]
        self.level = " | ".join(parts)

    def _pick_multi(self, label: str, value: str) -> None:
        self._multi_selections[label] = value
        for opt, btn in self._multi_btns[label].items():
            btn.setChecked(opt == value)
        self._sync_level_string()

        if self._scoring_engine and self._mode == "full":
            level_value = (
                value if label == "Level"
                else self._multi_selections.get("Level", "")
            )
            if level_value:
                suggested_score = self._scoring_engine.calculate_score(
                    self._tech_name, level_value
                )
                if suggested_score and suggested_score != "NONE":
                    self._set_score_visual(suggested_score)
            elif label == "Strike Area":
                suggested_score = self._scoring_engine.calculate_score(
                    self._tech_name, value
                )
                if suggested_score and suggested_score != "NONE":
                    self._set_score_visual(suggested_score)
            elif label == "Target":
                suggested_score = self._scoring_engine.calculate_score(
                    self._tech_name, value
                )
                if suggested_score and suggested_score != "NONE":
                    self._set_score_visual(suggested_score)

        if self._mode == "technique":
            self.accept()
