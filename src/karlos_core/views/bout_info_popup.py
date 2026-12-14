from __future__ import annotations

from karlos_core.views.componentes import apariencia, campo, seccion, clase

from typing import Optional

import qtawesome as qta
from PySide6.QtCore import (
    Qt,
)
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from karlos_core.views.theme import Palette, COLORES_REGISTRO, Typography
from karlos_core.views.componentes import hoja, estilo_boton
from karlos_core.views.animaciones import aparecer
_p = Palette()

_C_BG = _p.dialog_fill
_C_PANEL = _p.surface_2
_C_TEXT = _p.text_inverse
_C_MUTED = _p.grey_888
_C_ACCENT = _p.warning
_C_BORDER = _p.border_strong
_C_GREEN = _p.chart_green
_C_RED_AKA = _p.timeline_aka
_C_BLUE_AO = _p.ao_dark


_FONT_SIZE_LABEL = f"{Palette().medida_11}px"
_FONT_SIZE_INPUT = f"{Palette().medida_13}px"
_FASES_DEL_TORNEO = [
    "Eliminations",
    "Round of 32",
    "Round of 16",
    "Quarter-Final",
    "Semi-Final",
    "Repechage",
    "Bronze Medal",
    "Final",
]

_PAISES = [
    "Afghanistan", "Albania", "Algeria", "Andorra", "Argentina",
    "Armenia", "Australia", "Austria", "Azerbaijan",
    "Bahrain", "Belarus", "Belgium", "Benin", "Bosnia & Herzegovina",
    "Botswana", "Brazil", "Bulgaria", "Burkina Faso",
    "Cameroon", "Canada", "Chile", "China", "Colombia",
    "Congo DR", "Costa Rica", "Croatia", "Cuba", "Cyprus", "Czech Republic",
    "Denmark", "Dominican Republic",
    "Ecuador", "Egypt", "El Salvador", "England", "Estonia",
    "Finland", "France",
    "Georgia", "Germany", "Ghana", "Greece", "Guatemala",
    "Hong Kong", "Hungary",
    "Iceland", "India", "Indonesia", "Iran", "Iraq", "Ireland",
    "Israel", "Italy", "Ivory Coast",
    "Jamaica", "Japan", "Jordan",
    "Kazakhstan", "Kenya", "Kosovo", "Kuwait",
    "Latvia", "Lebanon", "Libya", "Lithuania", "Luxembourg",
    "Macau", "Madagascar", "Malaysia", "Mali", "Malta",
    "Mexico", "Moldova", "Monaco", "Montenegro", "Morocco",
    "Nepal", "Netherlands", "New Zealand", "Nicaragua",
    "Nigeria", "North Macedonia", "Norway",
    "Pakistan", "Palestine", "Panama", "Paraguay", "Peru",
    "Philippines", "Poland", "Portugal", "Puerto Rico",
    "Qatar",
    "Romania", "Russia", "Rwanda",
    "San Marino", "Saudi Arabia", "Scotland", "Senegal",
    "Serbia", "Singapore", "Slovakia", "Slovenia",
    "South Africa", "South Korea", "Spain", "Sri Lanka",
    "Sweden", "Switzerland", "Syria",
    "Taiwan", "Thailand", "Togo", "Trinidad & Tobago",
    "Tunisia", "Turkey", "Turkmenistan",
    "Uganda", "Ukraine", "United Arab Emirates", "Uruguay",
    "USA", "Uzbekistan",
    "Venezuela", "Vietnam",
    "Wales", "Zambia", "Zimbabwe",
]

_INPUT_STYLE_KARATE = (
    "QLineEdit{"
    f"background:{_C_PANEL};"
    f"color:{_C_TEXT};"
    f"border:{Palette().medida_1}px solid {_C_BORDER};"
    f"border-radius:{Palette().radius_control}px;"
    f"padding:{Palette().medida_6}px {Palette().space_12}px;"
    f"font-size:{Palette().size_body}px;"
    f"min-height:{Palette().medida_18}px;"
    "font-weight:400;"
    "}"
    "QLineEdit:focus{"
    f"border:{Palette().medida_1}px solid {_C_ACCENT};"
    "}"
)


_COMBO_STYLE_KARATE = (
    "QComboBox{"
    f"background:{_C_PANEL};"
    f"color:{_C_TEXT};"
    f"border:{Palette().medida_1}px solid {_C_BORDER};"
    f"border-radius:{Palette().radius_control}px;"
    f"padding:{Palette().medida_6}px {Palette().space_32}px {Palette().medida_6}px {Palette().space_12}px;"
    f"font-size:{Palette().size_body}px;"
    f"min-height:{Palette().medida_18}px;"
    "font-weight:400;"
    "}"
    "QComboBox:hover{"
    f"border:{Palette().medida_1}px solid {_C_ACCENT}66;"
    "}"
    "QComboBox:focus{"
    f"border:{Palette().medida_1}px solid {_C_ACCENT};"
    "}"
    "QComboBox::drop-down{"
    "subcontrol-origin:padding;"
    "subcontrol-position:top right;"
    f"width:{Palette().medida_28}px;"
    "border:none;"
    f"border-top-right-radius:{Palette().space_4}px;"
    f"border-bottom-right-radius:{Palette().space_4}px;"
    "}"
    "QComboBox::down-arrow{"
    f"color:{_C_ACCENT};"
    f"width:{Palette().medida_10}px;height:{Palette().medida_10}px;"
    "}"
    "QComboBox QAbstractItemView{"
    f"background:{_C_PANEL};"
    f"color:{_C_TEXT};"
    f"border:{Palette().medida_1}px solid {_C_BORDER};"
    f"border-radius:{Palette().radius_control}px;"
    f"padding:{Palette().space_4}px;"
    f"selection-background-color:{Palette().accent_soft};"
    f"selection-color:{_C_ACCENT};"
    "}"
)


_SAVE_BTN_STYLE = (
    "QPushButton{"
    f"background:{_C_ACCENT};"
    f"color:{_p.misc_grey_bg};"
    f"border:{Palette().medida_1}px solid {_C_ACCENT};"
    f"border-radius:{Palette().radius_control}px;"
    f"padding:{Palette().medida_10}px {Palette().space_32}px;"
    f"font-size:{Palette().size_body}px;"
    "font-weight:700;"
    "}"
    "QPushButton:hover{"
    f"background:{_C_ACCENT}DD;"
    "}"
    "QPushButton:pressed{"
    f"background:{_C_ACCENT}BB;"
    "}"
)

_CANCEL_BTN_STYLE = (
    "QPushButton{"
    "background:transparent;"
    f"color:{_C_MUTED};"
    f"border:{Palette().medida_1}px solid {_C_BORDER};"
    f"border-radius:{Palette().radius_control}px;"
    f"padding:{Palette().medida_10}px {Palette().space_24}px;"
    f"font-size:{Palette().size_body}px;"
    "font-weight:500;"
    "}"
    "QPushButton:hover{"
    f"background:{Palette().surface_2};"
    f"color:{_C_TEXT};"
    "}"
    "QPushButton:pressed{"
    f"background:{Palette().surface_2};"
    "}"
)

_SCROLLBAR_STYLE = (
    "QScrollArea{"
    "background:transparent;"
    "border:none;"
    "}"
    "QScrollBar:vertical{"
    f"background:{_C_BG};"
    f"width:{Palette().medida_6}px;"
    f"margin:{Palette().medida_0}px;"
    f"border-radius:{Palette().radius_control}px;"
    "}"
    "QScrollBar::handle:vertical{"
    f"background:{_C_BORDER};"
    f"min-height:{Palette().medida_30}px;"
    f"border-radius:{Palette().radius_control}px;"
    "}"
    "QScrollBar::handle:vertical:hover{"
    f"background:{_C_MUTED};"
    "}"
    "QScrollBar::add-line:vertical,"
    "QScrollBar::sub-line:vertical{"
    f"height:{Palette().medida_0}px;"
    "}"
    "QScrollBar::add-page:vertical,"
    "QScrollBar::sub-page:vertical{"
    "background:transparent;"
    "}"
)


def colores_de_esquinas(bout_info: dict, sport_id: str) -> tuple[str, str]:
    hexes = COLORES_REGISTRO
    try:
        defecto = list(BoutInfoPopup._datos_del_deporte(sport_id).get("corners") or ["Red", "Blue"])
    except Exception:
        defecto = ["Red", "Blue"]
    ca = (bout_info or {}).get("athlete_a_corner") or defecto[0]
    cb = (bout_info or {}).get("athlete_b_corner") or defecto[1]
    return hexes.get(ca, hexes["Red"]), hexes.get(cb, hexes["Blue"])


class BoutInfoPopup(QDialog):
    _KEY_TO_WIDGET: dict[str, str] = {
        "competition_name": "competition_name",
        "event_phase": "event_phase",
        "category_type": "category_type",
        "weight_category": "weight_category",
        "pool": "pool",
        "tatami": "tatami",
        "athlete_a_name": "athlete_a_name",
        "athlete_a_country": "athlete_a_country",
        "athlete_a_club": "athlete_a_club",
        "athlete_b_name": "athlete_b_name",
        "athlete_b_country": "athlete_b_country",
        "athlete_b_club": "athlete_b_club",
        "bout_number": "bout_number",
        "bout_round": "bout_round",
        "evaluator_name": "evaluator_name",
        "evaluator_institution": "evaluator_institution",
        "analysis_date": "analysis_date",
        "athlete_a_corner": "athlete_a_corner",
        "athlete_b_corner": "athlete_b_corner",
        "competition_type": "competition_type",
        "discipline": "discipline",
        "age_category": "age_category",
        "gender": "gender",
        "num_rounds": "num_rounds",
        "round_duration": "round_duration",
        "bout_winner": "bout_winner",
        "bout_ending": "bout_ending",
        "athlete_a_guard": "athlete_a_guard",
        "athlete_b_guard": "athlete_b_guard",
    }

    def __init__(
        self,
        athlete_a_label: str = "Athlete A",
        athlete_b_label: str = "Athlete B",
        parent: Optional[QWidget] = None,
        existing_data: Optional[dict[str, str]] = None,
        sport_id: Optional[str] = None,
        anotaciones: int = 0,
    ) -> None:
        super().__init__(parent)
        aparecer(self)
        from karlos_core.utils.i18n import I18n
        self._i18n = I18n()
        from karlos_core import catalogo
        sport_id = catalogo.activo().id if sport_id is None else sport_id
        self._sport_id = sport_id
        self._anotaciones = int(anotaciones or 0)
        self._datos = self._datos_del_deporte(sport_id)
        self.setObjectName("boutInfoPopup")
        self.setWindowTitle(self._i18n.t("bout.window_title"))

        self.setMinimumSize(Palette().medida_920, Palette().medida_620)
        self.resize(980, 630)
        self.setWindowFlags(
            Qt.Dialog | Qt.WindowCloseButtonHint
        )

        from datetime import datetime as _dt

        from karlos_core import identidad

        self._athlete_a_label = athlete_a_label
        self._athlete_b_label = athlete_b_label
        self.bout_info: dict[str, str] = {}
        self._existing_data = existing_data or {}

        self._settings = identidad.ajustes()
        if not self._existing_data.get("evaluator_name"):
            saved_name = self._settings.value("evaluator/name", "")
            if saved_name:
                self._existing_data["evaluator_name"] = saved_name
        if not self._existing_data.get("evaluator_institution"):
            saved_inst = self._settings.value("evaluator/institution", "")
            if saved_inst:
                self._existing_data["evaluator_institution"] = saved_inst
        if not self._existing_data.get("analysis_date"):
            self._existing_data["analysis_date"] = _dt.now().strftime("%Y-%m-%d")

        self._inputs: dict[str, QLineEdit] = {}
        self._combos: dict[str, QComboBox] = {}
        self._build()
        self._prefill()


    def _build(self) -> None:
        self.setStyleSheet(
            f"QDialog#boutInfoPopup{{background:{_C_BG};}}"
        )

        container = QWidget()
        container.setObjectName("boutInfoContainer")
        container.setStyleSheet(
            f"QWidget#boutInfoContainer{{"
            f"color:{_C_TEXT};"
            f""
            f"font-size:{Palette().size_body}px;"
            f"background:transparent;"
            "}"
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(Palette().medida_0, Palette().medida_0, Palette().medida_0, Palette().medida_0)
        root.setSpacing(Palette().medida_0)
        root.addWidget(container)

        inner_root = QVBoxLayout(container)
        inner_root.setContentsMargins(Palette().space_24, Palette().space_24, Palette().space_24, Palette().space_24)
        inner_root.setSpacing(Palette().medida_0)

        header = QHBoxLayout()
        header.setSpacing(Palette().medida_0)

        title_block = QVBoxLayout()
        title_block.setSpacing(Palette().medida_2)
        title = QLabel(self._i18n.t("bout.title"))
        title.setStyleSheet(
            f"color:{_C_TEXT};font-size:{Palette().size_display}px;font-weight:600;"
            f"letter-spacing:{Palette().medida_0}px;"
            "background:transparent;border:none;"
        )
        title_block.addWidget(title)
        header.addLayout(title_block)
        header.addStretch()
        inner_root.addLayout(header)

        inner_root.addSpacing(16)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        apariencia(sep, 'bout_info_popup_14')
        inner_root.addWidget(sep)
        inner_root.addSpacing(16)

        columns = QHBoxLayout()
        columns.setSpacing(Palette().medida_0)

        left_widget = QWidget()
        apariencia(left_widget, 'bout_info_popup_15')
        left_col = QVBoxLayout(left_widget)
        left_col.setContentsMargins(Palette().medida_0, Palette().medida_0, Palette().medida_20, Palette().medida_0)
        left_col.setSpacing(Palette().space_12)

        datos = self._datos
        t = self._i18n.t
        if datos.get("weights") and not datos.get("category_types"):
            self._add_section_header(
                left_col, t("bout.event_details"),
                icon_name="ph.calendar", icon_color=_C_MUTED,
            )
            piezas = [
                lambda l: self._add_field(l, "competition_name", t("bout.competition_name"), expand=True),
                lambda l: self._add_combo(l, "event_phase", t("bout.event_phase"),
                                          list(datos.get("phases", _FASES_DEL_TORNEO))),
                lambda l: self._add_field(l, "bout_number", t("bout.bout_number"), expand=True),
                lambda l: self._add_field(l, "bout_round", t("bout.round"), expand=True),
                lambda l: self._add_combo(l, "gender", t("bout.gender"), list(datos["weights"]),
                                          on_change=self._on_gender_changed),
            ]
            if datos.get("age_categories"):
                piezas.append(lambda l: self._add_combo(
                    l, "age_category", t("bout.age_category"), list(datos["age_categories"]),
                    on_change=self._on_gender_changed))
            piezas += [
                lambda l: self._add_combo(l, "weight_category", t("bout.weight_category"), []),
                lambda l: self._add_combo(l, "num_rounds", t("bout.num_rounds"),
                                          list(datos.get("rounds", ["3"])),
                                          on_change=self._on_rounds_changed),
                lambda l: self._add_combo(l, "round_duration", t("bout.round_duration"), []),
            ]
            for clave, rotulo, lista in (("competition_type", t("bout.competition_type"), "competition_types"),
                                         ("discipline", t("bout.discipline"), "disciplines")):
                if datos.get(lista):
                    piezas.append(lambda l, c=clave, r=rotulo, o=lista: self._add_combo(
                        l, c, r, list(datos[o])))
            self._en_pares(left_col, piezas)
            self._on_gender_changed()
            self._on_rounds_changed()
        else:
            self._add_section_header(
                left_col, t("bout.event_details"),
                icon_name="ph.calendar", icon_color=_C_MUTED,
            )
            self._en_pares(left_col, [
                lambda l: self._add_field(l, "competition_name", t("bout.competition_name"), expand=True),
                lambda l: self._add_combo(l, "event_phase", t("bout.event_phase"),
                                          list(self._datos.get("phases", _FASES_DEL_TORNEO))),
                lambda l: self._add_field(l, "bout_number", t("bout.bout_number"), expand=True),
                lambda l: self._add_field(l, "bout_round", t("bout.round"), expand=True),
            ])
            self._add_spacer(left_col, 8)
            self._add_section_header(
                left_col, t("bout.fight_setup"),
                icon_name="ph.hand-fist", icon_color=_C_MUTED,
            )
            self._en_pares(left_col, [
                lambda l: self._add_combo(
                    l, "category_type", t("bout.category_type"),
                    list(datos.get("category_types", [])), on_change=self._on_category_changed),
                lambda l: self._add_combo(l, "weight_category", t("bout.weight_category"), []),
                lambda l: self._add_combo(l, "num_rounds", t("bout.num_rounds"),
                                          list(datos.get("rounds", ["1"]))),
                lambda l: self._add_combo(l, "round_duration", t("bout.round_duration"),
                                          list(datos.get("round_duration", ["3 min"]))),
            ])
            self._add_row(left_col, [
                ("pool", t("bout.pool"), True, None),
                ("tatami", t("bout.tatami"), True,
                 [str(i) for i in range(1, int(datos.get("areas", 8)) + 1)]),
            ])

        decisiones = [tuple(d) for d in self._datos.get("decisions", [])]
        if decisiones:
            self._add_spacer(left_col, 8)
            self._add_section_header(
                left_col, self._i18n.t("bout.result"),
                icon_name="ph.flag-banner", icon_color=_C_MUTED,
            )
            self._en_pares(left_col, [
                lambda l: self._add_combo(l, "bout_winner", self._i18n.t("bout.winner"),
                                          [self._athlete_a_label, self._athlete_b_label]),
                lambda l: self._add_combo(l, "bout_ending", self._i18n.t("bout.decision"),
                                          [(f"{codigo} — {texto}", codigo) for codigo, texto in decisiones]),
            ])

        left_col.addStretch()
        columns.addWidget(left_widget, stretch=1)

        div = QFrame()
        div.setFrameShape(QFrame.VLine)
        div.setStyleSheet(
            f"background:{_C_BORDER};"
            f"min-width:{Palette().medida_1}px;max-width:{Palette().medida_1}px;"
            "border:none;"
        )
        columns.addWidget(div)

        right_widget = QWidget()
        apariencia(right_widget, 'bout_info_popup_16')
        right_col = QVBoxLayout(right_widget)
        right_col.setContentsMargins(Palette().medida_20, Palette().medida_0, Palette().medida_0, Palette().medida_0)
        right_col.setSpacing(Palette().space_12)

        a_label = self._athlete_a_label
        b_label = self._athlete_b_label
        colores = self._colores_del_deporte(self._sport_id)
        a_color = colores.get("aka", _C_RED_AKA)
        b_color = colores.get("ao", _C_BLUE_AO)

        self._add_section_header(
            right_col, a_label,
            icon_name="ph.user", icon_color=a_color,
        )
        guardias = list(self._datos.get("guards", []))
        self._atleta(right_col, "a", guardias)

        self._add_spacer(right_col, 8)
        self._add_section_header(
            right_col, b_label,
            icon_name="ph.user", icon_color=b_color,
        )
        self._atleta(right_col, "b", guardias)

        self._add_spacer(right_col, 8)
        self._add_section_header(
            right_col, self._i18n.t("bout.evaluator"),
            icon_name="ph.user-gear", icon_color=_C_MUTED,
        )
        self._en_pares(right_col, [
            lambda l: self._add_field(l, "evaluator_name", t("bout.evaluator_name"), expand=True),
            lambda l: self._add_field(l, "evaluator_institution", t("bout.institution"), expand=True),
            lambda l: self._add_field(l, "analysis_date", t("bout.analysis_date"), expand=True),
        ])

        right_col.addStretch()
        columns.addWidget(right_widget, stretch=1)

        inner_root.addLayout(columns, stretch=1)

        inner_root.addSpacing(16)

        actions = QHBoxLayout()
        actions.setSpacing(Palette().space_12)
        actions.addStretch()

        cancel_btn = QPushButton(self._i18n.t("bout.cancel"))
        cancel_btn.setStyleSheet(_CANCEL_BTN_STYLE)
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        actions.addWidget(cancel_btn)

        save_btn = QPushButton(self._i18n.t("bout.save"))
        clase(save_btn, 'clase', 'primario')
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.clicked.connect(self._on_save)
        save_btn.setDefault(True)
        actions.addWidget(save_btn)

        inner_root.addLayout(actions)
        hoja(self, inner_root, desplazable=True)
        for campo in self.findChildren(QLineEdit) + self.findChildren(QComboBox):
            campo.setFont(Typography.numerica())


    @property
    def _INPUT_STYLE(self) -> str:
        return _INPUT_STYLE_KARATE

    @property
    def _COMBO_STYLE(self) -> str:
        return _COMBO_STYLE_KARATE

    def _add_section_header(
        self,
        layout: QVBoxLayout,
        text: str,
        icon_name: Optional[str] = None,
        icon_color: str = _C_ACCENT,
    ) -> None:
        row = QHBoxLayout()
        row.setSpacing(Palette().medida_6)

        if icon_name:
            icon_lbl = QLabel()
            icon_lbl.setPixmap(
                qta.icon(icon_name, color=_C_MUTED).pixmap(16, 16)
            )
            icon_lbl.setFixedSize(Palette().medida_20, Palette().space_16)
            apariencia(icon_lbl, 'bout_info_popup_17')
            row.addWidget(icon_lbl)

        lbl = QLabel(text)
        lbl.setStyleSheet(
            f"color:{icon_color};font-size:{Palette().size_label}px;font-weight:600;"
            "letter-spacing:0px;"
            "background:transparent;border:none;"
        )
        row.addWidget(lbl)
        row.addStretch()
        layout.addLayout(row)

    def _add_spacer(self, layout: QVBoxLayout, size: int) -> None:
        layout.addSpacing(size)

    def _en_pares(self, layout: QVBoxLayout, piezas: list) -> None:
        for i in range(0, len(piezas), 2):
            fila = QHBoxLayout()
            fila.setSpacing(Palette().space_16)
            for poner in piezas[i:i + 2]:
                poner(fila)
            if len(piezas[i:i + 2]) == 1:
                fila.addStretch(1)
            layout.addLayout(fila)

    def _atleta(self, layout: QVBoxLayout, lado: str, guardias: list) -> None:
        t = self._i18n.t
        piezas = [lambda l: self._add_field(l, f"athlete_{lado}_name", t("bout.athlete_name"), expand=True)]
        if guardias:
            piezas.append(lambda l: self._add_combo(l, f"athlete_{lado}_guard", t("bout.guard"), guardias))
        piezas += [
            lambda l: self._add_combo(l, f"athlete_{lado}_country", t("bout.country"), _PAISES),
            lambda l: self._add_field(l, f"athlete_{lado}_club", t("bout.club"), expand=True),
        ]
        if len(piezas) == 3:
            self._add_field(layout, f"athlete_{lado}_name", t("bout.athlete_name"))
            piezas = piezas[1:]
        self._en_pares(layout, piezas)

    def _add_field(self, parent_layout, key: str, label: str, expand: bool = False) -> None:
        edit = QLineEdit()
        edit.setMinimumHeight(32)
        edit.setPlaceholderText(self._i18n.t("bout.placeholder"))
        grupo = campo(label[:1].upper() + label[1:].lower(), edit)
        if isinstance(parent_layout, QHBoxLayout) and expand:
            parent_layout.addWidget(grupo, 1)
        else:
            parent_layout.addWidget(grupo)
        self._inputs[key] = edit

    def _add_combo(self, parent_layout, key: str, label: str, items: list[str],
                   on_change: Optional[callable] = None) -> None:
        combo = QComboBox()
        combo.setMinimumHeight(32)
        combo.addItem(self._i18n.t("bout.select"), None)
        for item in items:
            texto, dato = item if isinstance(item, (tuple, list)) else (item, item)
            combo.addItem(texto, dato)
        if on_change:
            combo.currentIndexChanged.connect(on_change)
        grupo = campo(label[:1].upper() + label[1:].lower(), combo)
        if isinstance(parent_layout, QHBoxLayout):
            combo.setMinimumWidth(Palette().medida_0)
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            parent_layout.addWidget(grupo, 1)
        else:
            parent_layout.addWidget(grupo)
        self._combos[key] = combo

    def _add_row(
        self,
        layout: QVBoxLayout,
        fields: list[tuple[str, str, bool, Optional[list[str]]]],
    ) -> None:
        row = QHBoxLayout()
        row.setSpacing(Palette().space_16)
        for key, label, expand, items in fields:
            if items:
                combo = QComboBox()
                combo.setMinimumHeight(32)
                combo.addItem("—", None)
                for item in items:
                    combo.addItem(item, item)
                control = combo
                self._combos[key] = combo
            else:
                edit = QLineEdit()
                edit.setMinimumHeight(32)
                edit.setPlaceholderText("—")
                control = edit
                self._inputs[key] = edit

            row.addWidget(campo(label[:1].upper() + label[1:].lower(), control), 1 if expand else 0)
        layout.addLayout(row)


    @staticmethod
    def _datos_del_deporte(sport_id: str) -> dict:
        from karlos_core import catalogo
        try:
            paquete = catalogo.paquete(sport_id)
        except KeyError:
            return {}
        datos = dict(paquete.configuracion().get("bout_info", {}))
        return datos

    @staticmethod
    def _colores_del_deporte(sport_id: str) -> dict:
        from karlos_core import catalogo
        try:
            return dict(catalogo.paquete(sport_id).configuracion().get("colors", {}))
        except KeyError:
            return {}

    def _pesos_de(self, clave: str) -> list[str]:
        tabla = self._datos.get("weights", {}).get(clave, [])
        if isinstance(tabla, dict):
            edad = self._combos.get("age_category")
            return list(tabla.get(edad.currentData() if edad is not None else None, []))
        return list(tabla)

    def _duraciones_de(self, asaltos: str) -> list[str]:
        tabla = self._datos.get("round_duration", [])
        if isinstance(tabla, dict):
            return list(tabla.get(asaltos, []))
        return list(tabla)

    def _on_rounds_changed(self) -> None:
        duracion = self._combos.get("round_duration")
        asaltos = self._combos.get("num_rounds")
        if not duracion or not asaltos:
            return
        self._rellenar(duracion, self._duraciones_de(asaltos.currentData()))
    @staticmethod
    def _rellenar(combo, opciones: list[str]) -> None:
        actual = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        from karlos_core.utils.i18n import I18n
        combo.addItem(I18n().t("bout.select"), None)
        for opcion in opciones:
            combo.addItem(opcion, opcion)
        if actual in opciones:
            combo.setCurrentText(actual)
        combo.blockSignals(False)

    def _on_gender_changed(self) -> None:
        weight_combo = self._combos.get("weight_category")
        gender_combo = self._combos.get("gender")
        if not weight_combo or not gender_combo:
            return
        self._rellenar(weight_combo, self._pesos_de(gender_combo.currentData()))

    def _on_category_changed(self) -> None:
        weight_combo = self._combos.get("weight_category")
        category_combo = self._combos.get("category_type")
        if not weight_combo or not category_combo:
            return
        self._rellenar(weight_combo, self._pesos_de(category_combo.currentData()))


    _DEPENDIENTES = ("weight_category", "round_duration")

    def _restaurar(self, claves) -> None:
        for key in claves:
            widget_key = self._KEY_TO_WIDGET[key]
            value = self._existing_data.get(key, "")
            if not value:
                continue
            if widget_key in self._combos:
                combo = self._combos[widget_key]
                idx = combo.findData(value)
                if idx >= 0:
                    combo.setCurrentIndex(idx)
                elif combo.findText(value) >= 0:
                    combo.setCurrentText(value)
            elif widget_key in self._inputs:
                self._inputs[widget_key].setText(value)

    def _prefill(self) -> None:
        if not self._existing_data:
            self._on_gender_changed()
            self._on_category_changed()
            self._on_rounds_changed()
            return
        self._restaurar(self._KEY_TO_WIDGET)
        self._on_category_changed()
        self._on_gender_changed()
        self._on_rounds_changed()
        self._restaurar(self._DEPENDIENTES)

    def _on_save(self) -> None:
        self.bout_info = {}

        for key, widget_key in self._KEY_TO_WIDGET.items():
            if widget_key in self._combos:
                data = self._combos[widget_key].currentData()
                self.bout_info[key] = str(data) if data else ""
            elif widget_key in self._inputs:
                self.bout_info[key] = self._inputs[widget_key].text().strip()

        if self.bout_info.get("competition_name"):
            self.bout_info["bout_event"] = self.bout_info["competition_name"]

        _CORNER_HEX: dict[str, str] = {
            "Red": _C_RED_AKA, "Blue": _C_BLUE_AO, "White": _p.grey_light,
            "Black": f"{Palette().surface_2}", "Green": _C_GREEN, "Yellow": _C_ACCENT,
        }
        self.bout_info["athlete_a_color"], self.bout_info["athlete_b_color"] = \
            colores_de_esquinas(self.bout_info, self._sport_id)

        if self.bout_info.get("evaluator_name"):
            self._settings.setValue("evaluator/name", self.bout_info["evaluator_name"])
        if self.bout_info.get("evaluator_institution"):
            self._settings.setValue("evaluator/institution", self.bout_info["evaluator_institution"])

        self.accept()
