from __future__ import annotations

from karlos_core.views.componentes import apariencia

from karlos_core.views.theme import Palette

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from karlos_core.models.technique import AppColors
from karlos_core.utils.i18n import I18n


class WelcomeScreen(QWidget):
    new_session_requested = Signal()
    load_session_requested = Signal()
    recent_session_selected = Signal(str)

    def __init__(
        self,
        colors: AppColors,
        recent_sessions: Optional[list[dict]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._colors = colors
        self._recent_sessions = recent_sessions or []
        self._i18n = I18n()
        self._build_ui()

    def _build_ui(self) -> None:
        c = self._colors
        i18n = self._i18n
        apariencia(self, 'welcome_screen_100')

        layout = QVBoxLayout(self)
        layout.setContentsMargins(Palette().medida_80, Palette().medida_60, Palette().medida_80, Palette().medida_60)
        layout.setSpacing(Palette().medida_40)

        title_layout = QVBoxLayout()
        title_layout.setSpacing(Palette().space_8)

        from karlos_core import identidad
        title = QLabel(identidad.titulo().upper())
        title.setAlignment(Qt.AlignCenter)
        apariencia(title, 'welcome_screen_101')
        title_layout.addWidget(title)

        subtitle = QLabel(i18n.t("welcome.subtitle"))
        subtitle.setAlignment(Qt.AlignCenter)
        apariencia(subtitle, 'welcome_screen_102')
        title_layout.addWidget(subtitle)

        version = QLabel(i18n.t("welcome.version"))
        version.setAlignment(Qt.AlignCenter)
        apariencia(version, 'welcome_screen_103')
        title_layout.addWidget(version)

        layout.addLayout(title_layout)
        layout.addSpacing(24)

        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(Palette().space_24)

        new_card = self._create_action_card(
            i18n.t("welcome.new_session"),
            i18n.t("welcome.new_session_desc"),
            self.new_session_requested.emit,
        )
        cards_layout.addWidget(new_card)

        load_card = self._create_action_card(
            i18n.t("welcome.load_session"),
            i18n.t("welcome.load_session_desc"),
            self.load_session_requested.emit,
        )
        cards_layout.addWidget(load_card)

        layout.addLayout(cards_layout)
        layout.addSpacing(24)

        sep = QLabel()
        sep.setFixedHeight(Palette().medida_1)
        apariencia(sep, 'welcome_screen_104')
        layout.addWidget(sep)

        if self._recent_sessions:
            recent_label = QLabel(i18n.t("welcome.recent_sessions"))
            apariencia(recent_label, 'welcome_screen_109')
            layout.addWidget(recent_label)

            for session in self._recent_sessions[:5]:
                session_btn = self._create_recent_session_row(
                    session["name"], session["time_ago"], session["path"]
                )
                layout.addWidget(session_btn)

        layout.addStretch()

        footer = QHBoxLayout()
        footer.addStretch()

        settings_btn = QPushButton(i18n.t("welcome.settings"))
        settings_btn.setStyleSheet(self._get_footer_button_style())
        footer.addWidget(settings_btn)

        help_btn = QPushButton(i18n.t("welcome.help"))
        help_btn.setStyleSheet(self._get_footer_button_style())
        footer.addWidget(help_btn)

        layout.addLayout(footer)

    def _create_action_card(
        self, title: str, description: str, callback
    ) -> QWidget:
        c = self._colors
        card = QWidget()
        card.setFixedSize(Palette().medida_280, Palette().medida_180)
        card.setCursor(Qt.PointingHandCursor)

        apariencia(card, 'welcome_screen_105')

        layout = QVBoxLayout(card)
        layout.setContentsMargins(Palette().space_24, Palette().space_32, Palette().space_24, Palette().space_32)
        layout.setSpacing(Palette().space_12)

        title_lbl = QLabel(title.capitalize())
        title_lbl.setAlignment(Qt.AlignCenter)
        apariencia(title_lbl, 'welcome_screen_106')
        layout.addWidget(title_lbl)

        desc_lbl = QLabel(description)
        desc_lbl.setAlignment(Qt.AlignCenter)
        desc_lbl.setWordWrap(True)
        apariencia(desc_lbl, 'welcome_screen_107')
        layout.addWidget(desc_lbl)

        layout.addStretch()

        card.mousePressEvent = lambda e: callback()

        return card

    def _create_recent_session_row(
        self, name: str, time_ago: str, path: str
    ) -> QPushButton:
        c = self._colors
        btn = QPushButton(f"{name}    {time_ago}    →")
        btn.setFixedHeight(Palette().medida_36)
        btn.setCursor(Qt.PointingHandCursor)
        apariencia(btn, 'welcome_screen_108')
        btn.clicked.connect(lambda: self.recent_session_selected.emit(path))
        return btn

    def _get_footer_button_style(self) -> str:
        c = self._colors
        return (
            f"QPushButton{{"
            f"background:transparent;"
            f"color:{c.muted};"
            f"border:none;"
            f"padding:{Palette().medida_6}px {Palette().space_12}px;"
            ""
            f"font-size:{Palette().size_label}px;font-weight:400;"
            f"}}"
            f"QPushButton:hover{{"
            f"color:{c.text};"
            f"}}"
        )
