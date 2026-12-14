from __future__ import annotations

from karlos_core.views.componentes import apariencia, ControlSegmentado, clase

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from karlos_core.formato import COMPETIDORES
from karlos_core import catalogo
from karlos_core.models.technique import (
    AppColors,
    TaxonomyConfig,
    Technique,
)
from karlos_core.views.theme import Palette, Spacing, Typography
from karlos_core.utils.i18n import I18n


class AnnotationPanelView(QWidget):
    technique_clicked = Signal(Technique)
    athlete_changed = Signal(str)
    foul_requested = Signal(str)

    def __init__(
        self,
        config: TaxonomyConfig,
        sport_id: str = "",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._colors = config.colors
        self._sport_id = sport_id
        self._p = Palette.from_config(config.colors)
        self._athlete: str = "AKA"
        self._athlete_a_label = config.athlete_a_label
        self._athlete_b_label = config.athlete_b_label
        self._color_a: str = config.colors.aka
        self._color_b: str = config.colors.ao
        self._build()

    @property
    def athlete(self) -> str:
        return self._athlete

    def get_notes(self) -> str:
        return self.notes.toPlainText().strip()

    def clear_notes(self) -> None:
        self.notes.clear()

    def set_notes(self, texto: str) -> None:
        self.notes.setPlainText(texto or "")

    def set_athlete(self, athlete: str) -> None:
        self._set_athlete(athlete)

    def solo_atletas(self, activo: bool) -> None:
        self._scroll_tecnicas.setVisible(not activo)
        self.notes.setVisible(not activo)

    def lock_athlete(self, locked: bool) -> None:
        self.btn_aka.setEnabled(not locked)
        self.btn_ao.setEnabled(not locked)


    def _build(self) -> None:
        c = self._colors
        root = QVBoxLayout(self)
        root.setContentsMargins(Palette().space_16, Palette().space_16, Palette().space_16, Palette().space_16)
        root.setSpacing(Palette().space_8)

        self._build_athlete_switcher(root)

        self._build_technique_buttons(root)

        self.notes = QTextEdit()
        self.notes.setPlaceholderText(I18n().t("panel.notas"))
        self.notes.setMaximumHeight(Palette().medida_28)
        self.notes.setStyleSheet(
            f"background:{self._p.surface_2};color:{c.text};"
            f"border:{Palette().medida_1}px solid {Palette().border_default};"
            f"border-radius:{Palette().radius_control}px;font-size:{Palette().size_meta}px;padding:{Palette().medida_2}px {Palette().space_4}px;"
        )
        root.insertWidget(1, self.notes)

    def _build_athlete_switcher(self, root: QVBoxLayout) -> None:
        c = self._colors
        segmento = ControlSegmentado()
        row = segmento.fila
        row.setSpacing(0)

        self._label_a = self._athlete_a_label
        self._label_b = self._athlete_b_label
        self._corner_a = self._athlete_a_label
        self._corner_b = self._athlete_b_label

        self.btn_aka = QPushButton(self._label_a)
        self.btn_ao = QPushButton(self._label_b)
        for btn in [self.btn_aka, self.btn_ao]:
            btn.setCheckable(True)
            btn.setMinimumHeight(Palette().medida_28)
            btn.setMaximumHeight(Palette().medida_28)

        self._puntos_atleta = []
        for boton, color in ((self.btn_aka, self._p.aka), (self.btn_ao, self._p.ao)):
            punto = QFrame(boton)
            punto.setFixedSize(Palette().medida_6, Palette().medida_6)
            punto.move(8, 11)
            punto.setStyleSheet(f"background:{color};border:none;border-radius:{Palette().medida_3}px;")
            punto.setAttribute(Qt.WA_TransparentForMouseEvents)
            self._puntos_atleta.append(punto)
        self.btn_aka.clicked.connect(lambda: self._set_athlete("AKA"))
        self.btn_ao.clicked.connect(lambda: self._set_athlete("AO"))
        row.addWidget(self.btn_aka)
        row.addWidget(self.btn_ao)
        row.setContentsMargins(4, 4, 4, 4)
        root.addWidget(segmento)
        from karlos_core.views.animaciones import SelectorDeslizante
        self._selector_deslizante = SelectorDeslizante(segmento, [self.btn_aka, self.btn_ao])
        self._set_athlete("AKA")

    def _build_technique_buttons(self, root: QVBoxLayout, indice: Optional[int] = None) -> None:
        c = self._colors
        p = self._p
        self._grupos_tecnica: list = []
        self._grp_faltas = None
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        apariencia(scroll, 'annotation_panel_3')

        inner = QWidget()
        apariencia(inner, 'annotation_panel_4')
        gl = QVBoxLayout(inner)
        gl.setContentsMargins(Palette().medida_0, Palette().medida_0, Palette().medida_0, Palette().medida_0)
        gl.setSpacing(Palette().medida_2)

        categories: dict[str, list[Technique]] = {}
        for tech in self._config.techniques:
            categories.setdefault(tech.category, []).append(tech)

        for cat_name, techs in categories.items():
            grp = QGroupBox(cat_name.upper().replace("&", "&&"))
            apariencia(grp, 'annotation_panel_6')
            g = QVBoxLayout(grp)
            g.setSpacing(Palette().medida_1)
            g.setContentsMargins(Palette().medida_2, Palette().medida_2, Palette().medida_2, Palette().medida_2)

            row_w: Optional[QHBoxLayout] = None
            for i, tech in enumerate(techs):
                if i % 2 == 0:
                    row_w = QHBoxLayout()
                    row_w.setSpacing(Palette().medida_1)
                    g.addLayout(row_w)
                row_w.addWidget(self._tech_btn(tech))

            gl.addWidget(grp)
            self._grupos_tecnica.append(grp)

        if self._sport_id in catalogo.registrados() and catalogo.paquete(self._sport_id).configuracion().get("panel_de_faltas", False):
            foul_grp = QGroupBox(I18n().t("panel.faltas"))
            apariencia(foul_grp, 'annotation_panel_7')
            foul_layout = QHBoxLayout(foul_grp)
            foul_layout.setSpacing(Palette().medida_1)
            foul_layout.setContentsMargins(Palette().medida_2, Palette().medida_2, Palette().medida_2, Palette().medida_2)

            def _foul_btn(label, shortcut, emit_val):
                btn = QPushButton(f"{label} [{shortcut}]")
                btn.setMinimumHeight(Palette().compact_height)
                btn.setCursor(Qt.PointingHandCursor)
                apariencia(btn, 'annotation_panel_8')
                btn.clicked.connect(lambda: self.foul_requested.emit(emit_val))
                return btn

            for etiqueta, tecla, tipo in getattr(catalogo.paquete(self._sport_id), "faltas_del_panel", lambda: ())():
                foul_layout.addWidget(_foul_btn(etiqueta, tecla, tipo))

            gl.addWidget(foul_grp)
            self._grp_faltas = foul_grp
        gl.addStretch()
        scroll.setWidget(inner)
        if indice is None:
            root.addWidget(scroll, stretch=1)
        else:
            root.insertWidget(indice, scroll, 1)
        self._scroll_tecnicas = scroll

    ALTO_NOTAS_PRO = 36

    def alto_minimo_pro(self) -> int:
        alto = max(self.btn_aka.sizeHint().height(), self.btn_aka.height())
        notas = getattr(self, "notes", None)
        if notas is not None and not notas.isHidden():
            notas.setFixedHeight(self.ALTO_NOTAS_PRO)
            alto += self.ALTO_NOTAS_PRO
        return max(alto + Palette().space_32 + Palette().space_16, self.layout().minimumSize().height())

    def mostrar_tecnicas(self, visible: bool) -> None:
        self._tecnicas_visibles = visible
        self._scroll_tecnicas.setVisible(visible)
        for grp in getattr(self, "_grupos_tecnica", []):
            grp.setVisible(visible)
        if getattr(self, "_grp_faltas", None) is not None:
            self._grp_faltas.setVisible(visible)

    def _tech_btn(self, tech: Technique) -> QPushButton:
        label = (
            f"[{tech.abbr}] {tech.name}"
            if not tech.shortcut
            else f"[{tech.abbr}] {tech.name} [{tech.shortcut}]"
        )
        btn = QPushButton(label)
        btn.setMinimumHeight(Palette().compact_height)
        btn.setCursor(Qt.PointingHandCursor)
        p = self._p
        apariencia(btn, 'annotation_panel_5')
        btn.clicked.connect(
            lambda checked=False, t=tech: self.technique_clicked.emit(t)
        )
        return btn

    def set_corner_colors(self, color_a: str, color_b: str, name_a: str = "", name_b: str = "") -> None:
        self._color_a = Palette().aka
        self._color_b = Palette().ao
        if name_a:
            self._corner_a = name_a
        if name_b:
            self._corner_b = name_b
        self._label_a = f"{self._corner_a}" if self._corner_a else self._athlete_a_label
        self._label_b = f"{self._corner_b}" if self._corner_b else self._athlete_b_label
        self.btn_aka.setText(self._label_a)
        self.btn_ao.setText(self._label_b)
        self._refresh_athlete_buttons()

    def _set_athlete(self, athlete: str) -> None:
        self._athlete = athlete
        self._refresh_athlete_buttons()
        self.athlete_changed.emit(athlete)

    def _refresh_athlete_buttons(self) -> None:
        athlete = self._athlete
        for punto, codigo in zip(self._puntos_atleta, COMPETIDORES):
            punto.setVisible(athlete == codigo)
        self.btn_aka.setChecked(athlete == "AKA")
        self.btn_ao.setChecked(athlete == "AO")
        self._selector_deslizante.elegir(COMPETIDORES.index(athlete) if athlete in COMPETIDORES else -1)
        for control in (self.btn_aka, self.btn_ao):
            clase(control, 'clase', 'segmento')

    def _sw_style(self, color: str, active: bool) -> str:
        p = self._p
        if active:
            return (
                f"QPushButton{{background:{p.surface_3};color:{p.text_primary};"
                f"border-radius:{Palette().radius_control}px;font-size:{Palette().size_label}px;font-weight:700;"
                f"border:none;padding:{Palette().medida_2}px {Palette().medida_0}px;}}"
                f"QPushButton:hover{{background:{p.surface_3};}}"
            )
        return (
            f"QPushButton{{background:{p.surface_2};color:{p.text_secondary};"
            f"border-radius:{Palette().radius_control}px;font-size:{Palette().size_label}px;font-weight:600;"
            f"border:none;padding:{Palette().medida_2}px {Palette().medida_0}px;}}"
            f"QPushButton:hover{{background:{p.surface_3};color:{p.text_primary};"
            f"border-color:{p.border_hover};}}"
        )
