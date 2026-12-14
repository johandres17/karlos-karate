from __future__ import annotations

from karlos_core.views.theme import Palette
from karlos_core.views.componentes import hoja, poner_tecla

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDialog,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from karlos_core import catalogo
from karlos_core.models.technique import AppColors, RefereeStopType
from karlos_core.views.animaciones import aparecer


class RefereeStopPopup(QDialog):
    def __init__(
        self,
        athlete: str,
        colors: AppColors,
        stop_types: list[RefereeStopType],
        parent: Optional[QDialog] = None,
    ) -> None:
        super().__init__(parent)
        aparecer(self)
        from karlos_core.utils.i18n import I18n
        self._i18n = I18n()
        self.setWindowTitle(self._i18n.t("refstop.title"))
        self.setMinimumWidth(Palette().medida_380)
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)
        self.selected: Optional[str] = None
        self._build(athlete, colors, stop_types)

    def _build(
        self,
        athlete: str,
        colors: AppColors,
        stop_types: list[RefereeStopType],
    ) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(Palette().space_12)
        root.setContentsMargins(Palette().space_24, Palette().space_24, Palette().space_24, Palette().space_24)

        color = colors.aka if athlete == "AKA" else colors.ao
        athlete_label = catalogo.etiqueta(athlete)
        hdr = QLabel(self._i18n.t("refstop.cabecera", atleta=athlete_label))
        hdr.setStyleSheet(
            f"color:{colors.text};font-size:{Palette().size_display}px;font-weight:600;"
            "background:transparent;border:none;"
        )
        root.addWidget(hdr)

        root.addWidget(QLabel(self._i18n.t("refstop.select_reason")))

        for stop_type in stop_types:
            btn = QPushButton(
                f"[{stop_type.abbr}] {stop_type.name}"
            )
            btn.setMinimumHeight(Palette().medida_44)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet(
                f"QPushButton{{background:{Palette().surface_1};"
                f"color:{colors.text};"
                f"border:{Palette().medida_1}px solid {Palette().border_default};"
                f"border-radius:{Palette().radius_control}px;padding:{Palette().space_8}px {Palette().medida_14}px {Palette().space_8}px {Palette().medida_40}px;"
                f"font-size:{Palette().size_body}px;font-weight:600;text-align:left;}}"
                f"QPushButton:hover{{background:{Palette().surface_2};"
                f"border:{Palette().medida_1}px solid {Palette().border_hover};}}"
            )
            poner_tecla(btn, stop_type.shortcut)
            btn.clicked.connect(
                lambda _, n=stop_type.name, checked=True: self._select(n)
            )
            root.addWidget(btn)

            QShortcut(QKeySequence(stop_type.shortcut), self).activated.connect(
                lambda _, n=stop_type.name: self._select(n)
            )

        cancel_btn = QPushButton(self._i18n.t("refstop.cancel"))
        cancel_btn.setStyleSheet(
            f"QPushButton{{background:{colors.panel};color:{colors.muted};"
            f"border:{Palette().medida_1}px solid {Palette().border_default};"
            f"border-radius:{Palette().radius_control}px;padding:{Palette().space_8}px {Palette().space_16}px;font-size:{Palette().size_body}px;font-weight:500;}}"
            f"QPushButton:hover{{background:{Palette().surface_2};"
            f"color:{colors.text};}}"
        )
        cancel_btn.clicked.connect(self.reject)
        root.addWidget(cancel_btn)
        hoja(self, root)

    def _select(self, name: str) -> None:
        self.selected = name
        self.accept()