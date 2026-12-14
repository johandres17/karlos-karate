from __future__ import annotations

from karlos_core.views.componentes import apariencia

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from karlos_core.models.technique import AppColors
from karlos_core.views.theme import Palette, Typography
from karlos_core.views.componentes import hoja
from karlos_core.views.animaciones import aparecer


class FightEndPopup(QDialog):
    export_requested = Signal()
    analyze_other_athlete_requested = Signal()
    new_bout_requested = Signal()
    continue_current_requested = Signal()
    next_fight_requested = Signal()
    finish_and_export_requested = Signal()

    def __init__(
        self,
        fight_start: Optional[int],
        fight_end: Optional[int],
        duration: Optional[float],
        aka_count: int,
        ao_count: int,
        aka_label: str = "Athlete A (AKA)",
        ao_label: str = "Athlete B (AO)",
        colors: Optional[AppColors] = None,
        parent: Optional[QWidget] = None,
        current_athlete: str = "AKA",
        num_rounds: int = 0,
    ) -> None:
        super().__init__(parent)
        aparecer(self)
        self._fight_start = fight_start
        self._fight_end = fight_end
        self._duration = duration
        self._aka_count = aka_count
        self._ao_count = ao_count
        self._aka_label = aka_label
        self._ao_label = ao_label
        self._current_athlete = current_athlete
        self._both_analyzed = aka_count > 0 and ao_count > 0
        self._num_rounds = num_rounds

        self._p = Palette.from_config(colors) if colors else Palette()

        from karlos_core.utils.i18n import I18n
        self._i18n = I18n()
        self.setWindowTitle(self._i18n.t("fightend.title"))
        self.setModal(True)
        self.setMinimumWidth(Palette().medida_520)
        self.setMaximumWidth(Palette().medida_560)
        self._build_ui()

    def _build_ui(self) -> None:
        p = self._p
        apariencia(self, 'fight_end_popup_29')

        layout = QVBoxLayout(self)
        layout.setContentsMargins(Palette().space_32, Palette().medida_28, Palette().space_32, Palette().medida_28)
        layout.setSpacing(Palette().medida_20)

        title = QLabel(self._i18n.t("fightend.heading"))
        apariencia(title, 'fight_end_popup_30')
        layout.addWidget(title)

        sep1 = QLabel()
        sep1.setFixedHeight(Palette().medida_1)
        apariencia(sep1, 'fight_end_popup_32')
        layout.addWidget(sep1)

        stats_layout = QVBoxLayout()
        stats_layout.setSpacing(Palette().space_8)

        fs_str = str(self._fight_start) if self._fight_start is not None else "--"
        fe_str = str(self._fight_end) if self._fight_end is not None else "--"
        dur_str = f"{self._duration:.1f}s" if self._duration is not None else "--"

        stats_layout.addWidget(
            self._stat_row(self._i18n.t("fightend.fight_start"), self._i18n.t("fightend.frame", frame=fs_str))
        )
        stats_layout.addWidget(
            self._stat_row(self._i18n.t("fightend.fight_end"), self._i18n.t("fightend.frame", frame=fe_str))
        )
        stats_layout.addWidget(
            self._stat_row(self._i18n.t("fightend.duration"), dur_str)
        )
        stats_layout.addWidget(self._stat_spacer())
        stats_layout.addWidget(
            self._stat_row(
                self._aka_label,
                self._i18n.t("fightend.annotations", count=str(self._aka_count)),
                p.aka,
            )
        )
        stats_layout.addWidget(
            self._stat_row(
                self._ao_label,
                self._i18n.t("fightend.annotations", count=str(self._ao_count)) if self._ao_count > 0 else self._i18n.t("fightend.not_analyzed"),
                p.ao,
            )
        )

        if self._both_analyzed:
            total = self._aka_count + self._ao_count
            stats_layout.addWidget(self._stat_spacer())
            stats_layout.addWidget(
                self._stat_row(self._i18n.t("fightend.total"), self._i18n.t("fightend.records", count=str(total)))
            )

        layout.addLayout(stats_layout)

        t = self._i18n.t

        if self._both_analyzed:
            botones = [(t("fightend.save"), t("fightend.finish_export_desc"), self._on_finish_and_close)]
            if self._num_rounds > 0:
                botones.insert(0, (t("fightend.next_fight"), t("fightend.next_fight_desc"),
                                   self._on_next_fight))
        else:
            otro = self._ao_label if self._current_athlete == "AKA" else self._aka_label
            botones = [
                (t("fightend.continue"), t("fightend.continue_desc"), self._on_continue_current),
                (t("fightend.analyze", athlete=otro), t("fightend.analyze_desc"),
                 self._on_analyze_other),
            ]

        acciones = QHBoxLayout()
        acciones.setSpacing(Palette().space_8)
        for texto, pista, accion in botones:
            acciones.addWidget(self._boton(texto, pista, accion is botones[-1][2], accion))
        layout.addLayout(acciones)

        hoja(self, layout)

    def _boton(self, texto: str, pista: str, principal: bool, accion) -> QPushButton:
        control = QPushButton(texto)
        control.setCursor(Qt.PointingHandCursor)
        control.setToolTip(pista)
        control.setAutoDefault(principal)
        control.setDefault(principal)
        control.clicked.connect(lambda _=False: accion())
        return control

    def _stat_row(
        self,
        label: str,
        value: str,
        value_color: Optional[str] = None,
    ) -> QWidget:
        p = self._p
        row = QWidget()
        apariencia(row, 'fight_end_popup_34')
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(Palette().medida_0, Palette().medida_0, Palette().medida_0, Palette().medida_0)

        lbl = QLabel(label)
        apariencia(lbl, 'fight_end_popup_35')
        row_layout.addWidget(lbl)
        row_layout.addStretch()

        val = QLabel(value)
        val.setFont(Typography.numerica())
        color = value_color if value_color else p.text_primary
        val.setStyleSheet(
            f"color:{color};"
            ""
            f"font-size:{Palette().size_body}px;font-weight:500;"
            "background:transparent;border:none;"
        )
        row_layout.addWidget(val)

        return row

    def _stat_spacer(self) -> QWidget:
        spacer = QWidget()
        spacer.setFixedHeight(Palette().space_4)
        apariencia(spacer, 'fight_end_popup_36')
        return spacer

    def _on_finish_and_close(self) -> None:
        self.finish_and_export_requested.emit()
        self.accept()

    def _on_analyze_other(self) -> None:
        self.analyze_other_athlete_requested.emit()
        self.accept()

    def _on_continue_current(self) -> None:
        self.continue_current_requested.emit()
        self.accept()

    def _on_next_fight(self) -> None:
        self.next_fight_requested.emit()
        self.accept()
