from __future__ import annotations

from karlos_core.views.componentes import apariencia

from karlos_core.views.componentes import BarraCabecera, boton, pastilla
from karlos_core.views.theme import Typography

from typing import Any, Optional

import qtawesome as qta
from PySide6.QtCore import QEvent, QObject, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QKeyEvent, QPainter, QPalette
from PySide6.QtWidgets import (
    QAbstractItemView,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from karlos_core.models.technique import AppColors
from karlos_core.views.theme import Palette, Typography
from karlos_core import catalogo, identidad
from karlos_core.utils import recientes

_p = Palette()


class NumericTableItem(QTableWidgetItem):
    def __init__(self, value: int) -> None:
        super().__init__(str(value))
        self._numeric_value = value

    def __lt__(self, other: QTableWidgetItem) -> bool:
        if isinstance(other, NumericTableItem):
            return self._numeric_value < other._numeric_value
        return self.text() < other.text()


class _AccionesAlPasar(QObject):
    def __init__(self, tabla, columna):
        super().__init__(tabla)
        self._tabla = tabla
        self._columna = columna
        self._fila = -1
        tabla.setMouseTracking(True)
        tabla.viewport().installEventFilter(self)
        tabla.cellEntered.connect(lambda fila, _: self.mostrar(fila))

    def preparar(self, widget):
        efecto = QGraphicsOpacityEffect(widget)
        efecto.setOpacity(0.45)
        widget.setGraphicsEffect(efecto)
        widget.installEventFilter(self)
        for boton in widget.findChildren(QPushButton):
            boton.installEventFilter(self)

    def mostrar(self, fila):
        self._fila = fila
        self._tabla._fila_hover = fila
        self._tabla.viewport().update()
        for i in range(self._tabla.rowCount()):
            widget = self._tabla.cellWidget(i, self._columna)
            if widget is not None and widget.graphicsEffect() is not None:
                widget.graphicsEffect().setOpacity(1.0 if i == fila else 0.45)

    def eventFilter(self, objeto, evento):
        if evento.type() in (QEvent.Enter, QEvent.FocusIn) and objeto is not self._tabla.viewport():
            punto = objeto.mapTo(self._tabla.viewport(), objeto.rect().center())
            self.mostrar(self._tabla.rowAt(punto.y()))
        elif evento.type() == QEvent.Leave and objeto is self._tabla.viewport():
            from PySide6.QtGui import QCursor
            punto = self._tabla.viewport().mapFromGlobal(QCursor.pos())
            if not self._tabla.viewport().rect().contains(punto):
                self.mostrar(-1)
        return False


class _FilaHub(QStyledItemDelegate):
    def __init__(self, tabla):
        super().__init__(tabla)
        self._tabla = tabla
        p = Palette()
        self._hover = QBrush(QColor(p.surface_2))
        self._seleccion = QBrush(QColor(p.accent_soft))
        self._acento = QColor(p.text_primary)
        self._indicador = QBrush(QColor(p.accent))

    def paint(self, pintor, opcion, indice):
        seleccion = bool(opcion.state & QStyle.State_Selected)
        hover = self._tabla._fila_hover == indice.row()
        pintor.save()
        pintor.setClipRect(opcion.rect)
        if seleccion or hover:
            pintor.setRenderHint(QPainter.Antialiasing)
            pintor.setPen(Qt.NoPen)
            pintor.setBrush(self._seleccion if seleccion else self._hover)
            pintor.drawRoundedRect(QRectF(0, opcion.rect.y() + 1, self._tabla.viewport().width(), opcion.rect.height() - 2),
                                   Palette().radius_control, Palette().radius_control)
        if seleccion:
            pintor.fillRect(QRectF(0, opcion.rect.y() + 4, 2, opcion.rect.height() - 8), self._indicador)
        copia = QStyleOptionViewItem(opcion)
        self.initStyleOption(copia, indice)
        copia.state &= ~(QStyle.State_Selected | QStyle.State_MouseOver | QStyle.State_HasFocus)
        copia.backgroundBrush = QBrush(Qt.NoBrush)
        if seleccion:
            copia.palette.setColor(QPalette.Text, self._acento)
        self._tabla.style().drawControl(QStyle.CE_ItemViewItem, copia, pintor, self._tabla)
        pintor.restore()


class ProjectHubView(QWidget):
    load_folder_requested = Signal()
    load_folder_from_path = Signal(str)
    export_dataset_requested = Signal()
    export_selected_requested = Signal(list)
    session_double_clicked = Signal(int)
    delete_session_requested = Signal(int)
    edit_bout_info_requested = Signal(int)
    round_changed_requested = Signal(int)
    new_round_requested = Signal()
    manage_rounds_requested = Signal()
    volver_al_inicio = Signal()
    cargar_dados = Signal(int)
    marcar_concluido = Signal(int)
    borrar_anotaciones = Signal(int)

    _ESTILO_MENU = (
        f"QMenu{{background:{_p.surface_2};color:{_p.text_bright};"
        f"border:{Palette().medida_1}px solid {Palette().border_default};border-radius:{Palette().radius_control}px;"
        f"padding:{Palette().medida_5}px;}}"
        f"QMenu::item{{padding:{Palette().medida_6}px {Palette().space_24}px {Palette().medida_6}px {Palette().space_12}px;border-radius:{Palette().radius_control}px;}}"
        f"QMenu::item:selected{{background:{Palette().surface_2};}}"
        f"QMenu::item:disabled{{color:{Palette().text_disabled};}}"
        f"QMenu::separator{{height:{Palette().medida_1}px;background:{Palette().surface_2};"
        f"margin:{Palette().medida_5}px {Palette().space_8}px;}}"
    )

    COL_ID = 0
    COL_VIDEO = 1
    COL_ATHLETES = 2
    COL_CATEGORY = 3
    COL_DUR = 4
    COL_ANNOTATIONS = 5
    COL_SCORE = 6
    COL_STATUS = 7
    COL_ACTIONS = 8

    _RECENT_KEY = recientes.CLAVE
    _ESTILO_ICONO = (f"QPushButton{{background:transparent;border:none;border-radius:{Palette().radius_control}px;}}"
                     f"QPushButton:hover{{background:{Palette().surface_2};}}"
                     "QPushButton:disabled{background:transparent;}")
    _ESTILO_BOTON = (f"QToolButton{{background:transparent;color:{Palette().text_primary};"
                     f"border:{Palette().medida_1}px solid {Palette().border_default};border-radius:{Palette().radius_control}px;"
                     f"font-size:{Palette().size_body}px;font-weight:500;padding:{Palette().medida_0}px {Palette().space_12}px;"
                     f"min-height:{Palette().medida_30}px;max-height:{Palette().medida_30}px;}}"
                     f"QToolButton:hover{{border-color:{Palette().text_secondary};}}")
    _MAX_RECENT = 5

    _STATUS_STYLES: dict[str, dict[str, str]] = {
        "Pending": {"bg": f"{Palette().text_disabled}", "fg": None},
        "In Progress": {"bg": f"{Palette().accent_soft}", "fg": _p.misc_orange},
        "Completed": {"bg": f"{Palette().accent_soft}", "fg": _p.misc_green_bright},
    }

    def __init__(
        self,
        colors: AppColors,
        sport_meta: Optional[dict[str, str]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._colors = colors
        self._sport_meta = sport_meta or {}
        self._sessions: list[Any] = []
        self._active_filter: str = "All"
        self._sort_column: int = -1
        self._sort_order: Qt.SortOrder = Qt.SortOrder.AscendingOrder

        from karlos_core.utils.i18n import I18n
        self._i18n = I18n()

        self._build_ui()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._table.setFocus()

        self.setAcceptDrops(True)

        self._i18n.language_changed.connect(self._refresh_strings)


    def _build_ui(self) -> None:
        c = self._colors
        self.setObjectName("ProjectHub")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        apariencia(self, 'project_hub_74')
        root = QVBoxLayout(self)
        root.setContentsMargins(Palette().medida_0, Palette().medida_0, Palette().medida_0, Palette().medida_0)
        root.setSpacing(Palette().medida_0)

        brand_bar = BarraCabecera()
        brand_layout = brand_bar.fila

        import os as _os
        from karlos_core.utils.resource_path import resource_path
        logo_path = str(resource_path(
            "karlos_core", "assets", "logos", "karlitos.png"
        ))
        logo_img = QLabel()
        if _os.path.exists(logo_path):
            from PySide6.QtGui import QPixmap
            pix = QPixmap(logo_path).scaled(
                26, 26,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            logo_img.setPixmap(pix)
        apariencia(logo_img, 'project_hub_75')
        self._btn_inicio = boton(self._i18n.t("analisis.inicio"), 'fantasma')
        self._btn_inicio.setToolTip(self._i18n.t("analisis.inicio_tip"))
        self._btn_inicio.clicked.connect(self.volver_al_inicio.emit)
        self._btn_inicio.setVisible(bool(catalogo.activo().tiempo_movimiento())
                                     or len(catalogo.registrados()) > 1)
        brand_layout.addWidget(self._btn_inicio)
        brand_layout.addWidget(logo_img)
        logo_img.hide()

        self._title_label = QLabel(identidad.titulo().upper())
        self._title_label.setTextFormat(Qt.RichText)
        apariencia(self._title_label, 'project_hub_76')
        self._title_label.setText(f"KARLOS <span style='color:{c.muted}'>{catalogo.activo().nombre}</span>")
        brand_layout.addWidget(self._title_label)
        self._etiqueta_analisis = pastilla()
        self._etiqueta_analisis.setVisible(False)
        brand_layout.addWidget(self._etiqueta_analisis)
        brand_layout.addStretch()

        etiqueta_pasada = QLabel(self._i18n.t("hub.round_active"))
        apariencia(etiqueta_pasada, 'project_hub_77')
        etiqueta_pasada.hide()
        self._round_label = etiqueta_pasada

        from PySide6.QtWidgets import QComboBox
        self._round_combo = QComboBox()
        self._round_combo.setMinimumWidth(Palette().medida_170)
        self._round_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self._round_combo.setToolTip(self._i18n.t("hub.round_active"))
        apariencia(self._round_combo, 'project_hub_78')
        self._round_combo.currentIndexChanged.connect(self._on_round_combo_changed)
        brand_layout.addWidget(self._round_combo)

        self._new_round_btn = QPushButton()
        self._new_round_btn.setIcon(qta.icon("ph.plus", color=c.muted))
        self._new_round_btn.setToolTip(self._i18n.t("hub.round_new"))
        self._new_round_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._new_round_btn.setFixedSize(Palette().medida_28, Palette().medida_28)
        self._new_round_btn.setStyleSheet(self._ESTILO_ICONO)
        self._new_round_btn.clicked.connect(self.new_round_requested.emit)
        brand_layout.addWidget(self._new_round_btn)

        self._manage_btn = QPushButton()
        self._manage_btn.setIcon(qta.icon("ph.gear", color=c.muted))
        self._manage_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._manage_btn.setToolTip(self._i18n.t("hub.round_manage"))
        self._manage_btn.setFixedSize(Palette().medida_28, Palette().medida_28)
        self._manage_btn.setStyleSheet(self._ESTILO_ICONO)
        self._manage_btn.clicked.connect(self.manage_rounds_requested.emit)
        brand_layout.addWidget(self._manage_btn)

        self._analisis_elegido = "complete"


        root.addWidget(brand_bar)

        content = QVBoxLayout()
        content.setContentsMargins(Palette().space_16, Palette().space_16, Palette().space_16, Palette().space_16)
        content.setSpacing(Palette().space_12)

        action_bar = QHBoxLayout()
        action_bar.setSpacing(Palette().space_8)

        from PySide6.QtWidgets import QToolButton

        self._load_btn = QToolButton()
        self._load_btn.setText(self._i18n.t("hub.load_folder"))
        self._load_btn.setIcon(qta.icon("ph.folder-open", color=c.muted))
        self._load_btn.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self._load_btn.setPopupMode(
            QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self._load_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._load_btn.setFixedHeight(Palette().space_32)
        self._load_btn.setStyleSheet(self._ESTILO_BOTON + f"QToolButton::menu-button{{border:none;width:{Palette().space_16}px;}}")
        self._load_btn.clicked.connect(self.load_folder_requested.emit)
        self._recent_menu = QMenu(self)
        self._recent_menu.setStyleSheet(self._ESTILO_MENU)
        self._recent_menu.aboutToShow.connect(self._populate_recent_menu)
        self._load_btn.setMenu(self._recent_menu)
        action_bar.addWidget(self._load_btn)

        self._export_btn = QToolButton()
        self._export_btn.setText(self._i18n.t("hub.export"))
        self._export_btn.setIcon(qta.icon("ph.export", color=c.muted))
        self._export_btn.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self._export_btn.setPopupMode(
            QToolButton.ToolButtonPopupMode.InstantPopup)
        self._export_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._export_btn.setFixedHeight(Palette().space_32)
        self._export_btn.setStyleSheet(self._ESTILO_BOTON + f"QToolButton::menu-indicator{{width:{Palette().medida_0}px;}}")
        menu_export = QMenu(self)
        menu_export.setStyleSheet(self._ESTILO_MENU)
        self._acc_export_todo = menu_export.addAction(
            self._i18n.t("hub.export_dataset"))
        self._acc_export_todo.triggered.connect(
            self.export_dataset_requested.emit)
        self._acc_export_sel = menu_export.addAction(
            self._i18n.t("hub.export_selected"))
        self._acc_export_sel.setEnabled(False)
        self._acc_export_sel.triggered.connect(self._emit_export_selected)
        self._export_btn.setMenu(menu_export)
        action_bar.addWidget(self._export_btn)

        action_bar.addStretch()

        self._chip_all = self._make_filter_chip(
            self._i18n.t("hub.status_all"), True, "All")
        self._chip_in_progress = self._make_filter_chip(
            self._i18n.t("hub.status_in_progress"), False, "In Progress")
        self._chip_pending = self._make_filter_chip(
            self._i18n.t("hub.status_pending"), False, "Pending")
        self._chip_completed = self._make_filter_chip(
            self._i18n.t("hub.status_completed"), False, "Completed")
        for chip in (self._chip_all, self._chip_in_progress,
                     self._chip_pending, self._chip_completed):
            action_bar.addWidget(chip)

        action_bar.addStretch()

        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText(
            self._i18n.t("hub.search_placeholder")
        )
        self._search_input.setClearButtonEnabled(True)
        self._search_input.setMinimumWidth(Palette().medida_200)
        self._search_input.setMaximumWidth(Palette().medida_260)
        self._search_input.setFixedHeight(Palette().space_32)
        self._search_input.setCursor(Qt.CursorShape.IBeamCursor)
        self._search_input.addAction(
            qta.icon("ph.magnifying-glass", color=c.muted),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        apariencia(self._search_input, 'project_hub_79')
        self._search_input.textChanged.connect(self._apply_all_filters)
        action_bar.addWidget(self._search_input)
        content.addLayout(action_bar)

        self._content_stack = QStackedWidget()

        self._empty_page = self._build_empty_state()
        self._content_stack.addWidget(self._empty_page)

        self._table_page = QWidget()
        table_layout = QVBoxLayout(self._table_page)
        table_layout.setContentsMargins(Palette().medida_0, Palette().medida_0, Palette().medida_0, Palette().medida_0)
        table_layout.setSpacing(Palette().medida_0)

        self._table = QTableWidget(0, 9)
        self._table._fila_hover = -1
        self._table.setItemDelegate(_FilaHub(self._table))
        self._table.setFont(Typography.numerica())
        self._refresh_table_headers()
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        self._table.setAlternatingRowColors(False)
        self._table.verticalHeader().setVisible(False)
        self._table.setShowGrid(False)
        self._table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._table.customContextMenuRequested.connect(self._on_context_menu)

        header = self._table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(self.COL_ID, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(self.COL_VIDEO, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(self.COL_ATHLETES, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(self.COL_CATEGORY, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(self.COL_DUR, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(self.COL_ANNOTATIONS, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(self.COL_SCORE, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(self.COL_STATUS, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(self.COL_ACTIONS, QHeaderView.ResizeMode.Fixed)

        header.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self._table.setColumnWidth(self.COL_ID, 52)
        self._table.setColumnWidth(self.COL_VIDEO, 280)
        self._table.setColumnWidth(self.COL_ATHLETES, 240)
        self._table.setColumnWidth(self.COL_CATEGORY, 108)
        self._table.setColumnWidth(self.COL_DUR, 100)
        self._table.setColumnWidth(self.COL_ANNOTATIONS, 104)
        self._table.setColumnWidth(self.COL_SCORE, 104)
        self._table.setColumnWidth(self.COL_STATUS, 152)
        self._table.setColumnWidth(self.COL_ACTIONS, 72)
        self._table.verticalHeader().setDefaultSectionSize(Palette().option_height)
        self._acciones_hover = _AccionesAlPasar(self._table, self.COL_ACTIONS)
        self._table.setColumnHidden(self.COL_ID, True)

        self._table.itemDoubleClicked.connect(self._on_item_double_clicked)

        header.setSectionsClickable(True)
        header.setSortIndicatorShown(True)
        header.sectionClicked.connect(self._on_header_clicked)

        apariencia(self._table, 'project_hub_80')
        self._table.itemSelectionChanged.connect(self._on_selection_changed)

        table_layout.addWidget(self._table)
        self._content_stack.addWidget(self._table_page)
        content.addWidget(self._content_stack, stretch=1)

        root.addLayout(content, stretch=1)


    def _build_empty_state(self) -> QWidget:
        c = self._colors
        page = QWidget()
        apariencia(page, 'project_hub_81')
        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(Palette().space_8)

        self._empty_heading = QLabel(self._i18n.t("hub.empty_heading"))
        apariencia(self._empty_heading, 'project_hub_82')
        self._empty_heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._empty_heading)

        self._empty_hint = QLabel(self._i18n.t("hub.empty_hint"))
        apariencia(self._empty_hint, 'project_hub_83')
        self._empty_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._empty_hint)

        self._empty_formats = QLabel(self._i18n.t("hub.empty_formats"))
        apariencia(self._empty_formats, 'project_hub_84')
        self._empty_formats.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._empty_formats)

        return page


    def _make_filter_chip(self, text: str, active: bool, canonical_label: str) -> QPushButton:
        c = self._colors
        btn = QPushButton(text)
        btn.setCheckable(True)
        btn.setChecked(active)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setMinimumHeight(Palette().medida_30)
        self._style_chip(btn, active)
        btn.clicked.connect(lambda: self._on_chip_toggled(canonical_label, btn))
        return btn

    def _style_chip(self, btn: QPushButton, active: bool) -> None:
        c = self._colors
        if active:
            apariencia(btn, 'project_hub_87')
        else:
            apariencia(btn, 'project_hub_88')

    def _on_chip_toggled(self, canonical_label: str, sender: QPushButton) -> None:
        if self._active_filter == canonical_label:
            sender.setChecked(True)
            return
        self._active_filter = canonical_label
        for chip, name in [
            (self._chip_all, "All"),
            (self._chip_in_progress, "In Progress"),
            (self._chip_pending, "Pending"),
            (self._chip_completed, "Completed"),
        ]:
            chip.setChecked(name == canonical_label)
            self._style_chip(chip, name == canonical_label)
        self._apply_all_filters(self._search_input.text())


    def set_sessions(self, sessions: list[Any]) -> None:
        self._sessions = sessions
        self._update_summary_cards()

        if not sessions:
            self._content_stack.setCurrentIndex(0)
            self._table.setRowCount(0)
            return

        self._content_stack.setCurrentIndex(1)
        self._table.setSortingEnabled(False)
        self._table.setRowCount(0)
        self._table.setRowCount(len(sessions))

        for row, session in enumerate(sessions):
            meta = getattr(session, "bout_metadata", None) or {}
            annotations: list = getattr(session, "annotations", []) or []

            id_item = NumericTableItem(session.id)
            id_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            id_item.setFont(Typography.numerica())
            self._table.setItem(row, self.COL_ID, id_item)

            video_item = QTableWidgetItem(session.video_name)
            video_item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            video_item.setToolTip(session.video_name)
            self._table.setItem(row, self.COL_VIDEO, video_item)

            aka_name = meta.get("athlete_a_name", "AKA")
            ao_name = meta.get("athlete_b_name", "AO")
            athletes_text = (
                f"{aka_name}  vs  {ao_name}"
                if (aka_name or ao_name) and (aka_name != "AKA" or ao_name != "AO")
                else "—"
            )
            athletes_item = QTableWidgetItem(athletes_text)
            athletes_item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            self._table.setItem(row, self.COL_ATHLETES, athletes_item)

            category_text = meta.get("weight_category", "") or "—"
            category_item = QTableWidgetItem(category_text)
            category_item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            self._table.setItem(row, self.COL_CATEGORY, category_item)

            dur_text = self._format_duration(session.duration_s)
            dur_item = QTableWidgetItem(dur_text)
            dur_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            dur_item.setFont(Typography.numerica())
            self._table.setItem(row, self.COL_DUR, dur_item)

            ann_count = len(annotations)
            ann_item = QTableWidgetItem(str(ann_count))
            ann_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            ann_item.setFont(Typography.numerica())
            sigla = self._sigla_analisis(meta.get("analysis", ""))
            if sigla:
                ann_item.setText(f"{ann_count}  {sigla[0]}")
                ann_item.setToolTip(sigla[1])
            if ann_count > 0:
                ann_item.setForeground(QColor(self._colors.text))
            else:
                ann_item.setForeground(QColor(f"{Palette().text_disabled}"))
            self._table.setItem(row, self.COL_ANNOTATIONS, ann_item)

            puntos = catalogo.activo().reglamento.puntos
            aka_score = sum(
                puntos(a.score)
                for a in annotations
                if getattr(a, "athlete", "") == "AKA"
            )
            ao_score = sum(
                puntos(a.score)
                for a in annotations
                if getattr(a, "athlete", "") == "AO"
            )
            if aka_score + ao_score > 0:
                if aka_score > ao_score:
                    score_text = f"{aka_score}–{ao_score}  AKA"
                    score_color = self._colors.aka
                elif ao_score > aka_score:
                    score_text = f"{aka_score}–{ao_score}  AO"
                    score_color = _p.ao_dark
                else:
                    score_text = f"{aka_score}–{ao_score} ="
                    score_color = self._colors.muted
            else:
                score_text = "—"
                score_color = f"{Palette().text_disabled}"

            score_item = QTableWidgetItem(score_text)
            score_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            score_item.setFont(Typography.numerica())
            score_item.setForeground(QColor(score_color))
            self._table.setItem(row, self.COL_SCORE, score_item)

            needs_review = (
                session.status == "Completed"
                and getattr(session, "_needs_review_reasons", None)
            )
            if needs_review:
                status_display = f"{self._texto_estado('Completed')} ⚠"
                status_bg = f"{Palette().accent_soft}"
                status_fg = _p.accent
            else:
                status_display = self._texto_estado(session.status)
                style = self._STATUS_STYLES.get(session.status, self._STATUS_STYLES["Pending"])
                status_bg = style["bg"]
                status_fg = style["fg"] if style["fg"] else self._colors.muted

            status_item = QTableWidgetItem(status_display)
            status_item.setData(Qt.ItemDataRole.UserRole, session.status)
            status_item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            del status_bg
            status_item.setForeground(QColor(status_fg))

            if needs_review:
                reasons = getattr(session, "_needs_review_reasons", [])
                tooltip = self._i18n.t("hub.calidad_falla") + "\n" + "\n".join(f"  • {r}" for r in reasons)
                status_item.setToolTip(tooltip)

            self._table.setItem(row, self.COL_STATUS, status_item)
            estado_widget = QWidget()
            estado_layout = QHBoxLayout(estado_widget)
            estado_layout.setContentsMargins(16, 4, 16, 4)
            pastilla = QLabel("●  " + status_display.replace(" ⚠", ""))
            pastilla.setMinimumWidth(pastilla.sizeHint().width() + 16)
            pastilla.setStyleSheet(f"color:{status_fg};background:{_p.surface_2};"
                                   f"border:none;border-radius:{Palette().radius_card}px;padding:{Palette().space_4}px {Palette().space_8}px;font-size:{Palette().size_meta}px;")
            pastilla.setToolTip(status_item.toolTip())
            estado_layout.addWidget(pastilla)
            estado_layout.addStretch()
            self._table.setCellWidget(row, self.COL_STATUS, estado_widget)


            actions_widget = QWidget()
            actions_layout = QHBoxLayout(actions_widget)
            actions_layout.setContentsMargins(Palette().medida_0, Palette().medida_0, Palette().medida_0, Palette().medida_0)
            actions_layout.setSpacing(Palette().space_4)
            actions_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

            estilo_icono = (
                f"QPushButton{{background:transparent;border:none;padding:{Palette().medida_2}px;}}"
                f"QPushButton:enabled:hover{{background:{Palette().surface_2};"
                f"border-radius:{Palette().radius_control}px;}}"
            )
            edit_btn = QPushButton()
            edit_btn.setToolTip(self._i18n.t("hub.tt_open"))
            edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            edit_btn.setFlat(True)
            edit_btn.setStyleSheet(estilo_icono)
            edit_btn.setIconSize(edit_btn.iconSize().scaled(
                16, 16, Qt.AspectRatioMode.KeepAspectRatio))
            edit_btn.setIcon(qta.icon("ph.pencil-simple", color=self._colors.muted))
            edit_btn.clicked.connect(
                lambda checked=None, r=row: self.session_double_clicked.emit(r)
            )
            edit_btn.setFixedSize(28, 28)
            actions_layout.addWidget(edit_btn)

            self._table.setCellWidget(row, self.COL_ACTIONS, actions_widget)
            self._acciones_hover.preparar(actions_widget)

        self._apply_all_filters(self._search_input.text())
        for columna in range(self._table.columnCount()):
            cabecera = self._table.horizontalHeaderItem(columna)
            if cabecera is not None:
                cabecera.setTextAlignment((Qt.AlignRight if columna in (self.COL_ID, self.COL_DUR, self.COL_ANNOTATIONS, self.COL_SCORE) else Qt.AlignLeft) | Qt.AlignVCenter)
        self._table.setSortingEnabled(True)
        if self._sort_column < 0:
            self._sort_column = self.COL_ID
            self._sort_order = Qt.SortOrder.AscendingOrder
        self._table.sortItems(self._sort_column, self._sort_order)
        self._table.setCurrentItem(None)
        self._table.viewport().update()
        self._table.repaint()

    def refresh_table(self) -> None:
        self.set_sessions(self._sessions)


    def _update_summary_cards(self) -> None:
        total = len(self._sessions)
        cuenta = {
            "All": total,
            "In Progress": sum(1 for x in self._sessions
                               if x.status == "In Progress"),
            "Completed": sum(1 for x in self._sessions
                             if x.status == "Completed"),
        }
        cuenta["Pending"] = total - cuenta["In Progress"] - cuenta["Completed"]
        for chip, clave, etiqueta in (
                (self._chip_all, "All", "hub.status_all"),
                (self._chip_in_progress, "In Progress", "hub.status_in_progress"),
                (self._chip_pending, "Pending", "hub.status_pending"),
                (self._chip_completed, "Completed", "hub.status_completed")):
            n = cuenta[clave]
            chip.setText(f"{self._i18n.t(etiqueta)}  {n}" if n else
                         self._i18n.t(etiqueta))
            chip.setEnabled(bool(n) or clave == "All")


    def _apply_all_filters(self, text: str) -> None:
        query = text.strip().lower()
        status_filter = self._active_filter

        for row in range(self._table.rowCount()):
            if status_filter != "All":
                status_item = self._table.item(row, self.COL_STATUS)
                actual = status_item.data(Qt.ItemDataRole.UserRole) if status_item else None
                if actual != status_filter:
                    self._table.setRowHidden(row, True)
                    continue

            if query:
                if not self._row_matches_query(row, query):
                    self._table.setRowHidden(row, True)
                    continue

            self._table.setRowHidden(row, False)

    def _row_matches_query(self, row: int, query: str) -> bool:
        search_cols = [
            self.COL_VIDEO,
            self.COL_ATHLETES,
            self.COL_CATEGORY,
        ]
        for col in search_cols:
            item = self._table.item(row, col)
            if item and query in item.text().lower():
                return True
        return False


    @staticmethod
    def _id_corto(nombre: str) -> str:
        import re
        base = nombre.rsplit(".", 1)[0] if "." in nombre else nombre
        m = re.match(r"^(ID\d+)", base.strip(), re.IGNORECASE)
        return m.group(1).upper() if m else base

    def _sigla_analisis(self, codigo: str) -> tuple[str, str] | None:
        if not codigo or not catalogo.activo().tiempo_movimiento():
            return None
        siglas = {"technical_tactical": ("TT", "analisis.tt"),
                  "time_motion": ("TM", "analisis.tm"),
                  "complete": ("TT+TM", "analisis.completo")}
        if codigo not in siglas:
            return None
        sigla, clave = siglas[codigo]
        return sigla, self._i18n.t(clave)

    def _texto_estado(self, status: str) -> str:
        claves = {"Pending": "hub.status_pending",
                  "In Progress": "hub.status_in_progress",
                  "Completed": "hub.status_completed"}
        clave = claves.get(status)
        return self._i18n.t(clave) if clave else status

    @staticmethod
    def _format_duration(seconds: float) -> str:
        if seconds <= 0:
            return "—"
        total_secs = int(seconds)
        minutes = total_secs // 60
        secs = total_secs % 60
        return f"{minutes:02d}:{secs:02d}"


    def _on_header_clicked(self, logical_index: int) -> None:
        if logical_index == self.COL_ACTIONS:
            return
        if self._sort_column == logical_index:
            self._sort_order = (
                Qt.SortOrder.DescendingOrder
                if self._sort_order == Qt.SortOrder.AscendingOrder
                else Qt.SortOrder.AscendingOrder
            )
        else:
            self._sort_column = logical_index
            self._sort_order = Qt.SortOrder.AscendingOrder
        self._table.sortItems(self._sort_column, self._sort_order)


    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Return or event.key() == Qt.Key.Key_Enter:
            current_row = self._table.currentRow()
            if current_row >= 0:
                self.session_double_clicked.emit(current_row)
            return
        if event.key() == Qt.Key.Key_Delete or event.key() == Qt.Key.Key_Backspace:
            current_row = self._table.currentRow()
            if current_row >= 0:
                self.delete_session_requested.emit(current_row)
            return
        if event.key() == Qt.Key.Key_F and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self._search_input.setFocus()
            self._search_input.selectAll()
            return
        if event.key() == Qt.Key.Key_Down or event.key() == Qt.Key.Key_Up:
            self._table.setFocus()
            row = self._table.currentRow()
            direction = 1 if event.key() == Qt.Key.Key_Down else -1
            new_row = max(0, min(self._table.rowCount() - 1, row + direction))
            self._table.selectRow(new_row)
            return
        super().keyPressEvent(event)


    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            if path:
                self.load_folder_from_path.emit(path)
                event.acceptProposedAction()
                return
        event.ignore()


    def _on_item_double_clicked(self, item: QTableWidgetItem) -> None:
        self.session_double_clicked.emit(item.row())

    def _on_bout_info_clicked(self) -> None:
        if not self._sessions:
            return

        current = self._table.currentRow()

        if current < 0 or current >= len(self._sessions):
            for row in range(self._table.rowCount()):
                if not self._table.isRowHidden(row):
                    current = row
                    self._table.selectRow(current)
                    break

        if 0 <= current < len(self._sessions):
            self.edit_bout_info_requested.emit(current)

    def _on_context_menu(self, pos) -> None:
        row = self._table.rowAt(pos.y())
        if row < 0 or row >= len(self._sessions):
            return
        menu, acciones = self._construir_menu(row)
        elegida = menu.exec(self._table.viewport().mapToGlobal(pos))
        if elegida is None:
            return
        señal = acciones.get(elegida)
        if señal is not None:
            señal.emit(row)

    def _construir_menu(self, fila: int = -1):
        menu = QMenu(self)
        menu.setStyleSheet(self._ESTILO_MENU)
        open_action = menu.addAction(
            qta.icon("ph.pencil-simple", color=self._colors.text), self._i18n.t("hub.ctx_open")
        )
        acciones = {open_action: self.session_double_clicked}
        menu.addSeparator()
        acciones[menu.addAction(
            qta.icon("ph.info", color=self._colors.text),
            self._i18n.t("hub.ctx_bout_info"))] = self.edit_bout_info_requested
        menu.addSeparator()
        acciones[menu.addAction(
            qta.icon("ph.upload-simple", color=self._colors.text),
            self._i18n.t("hub.carregar_dados"))] = self.cargar_dados
        menu.addSeparator()
        terminado = (0 <= fila < len(self._sessions)
                     and self._sessions[fila].status == "Completed")
        acciones[menu.addAction(
            qta.icon("ph.check-circle" if not terminado else "ph.arrow-counter-clockwise",
                     color=self._colors.text),
            self._i18n.t("hub.ctx_unmark_done") if terminado
            else self._i18n.t("hub.ctx_mark_done"))] = self.marcar_concluido
        acciones[menu.addAction(
            qta.icon("ph.eraser", color=_p.danger),
            self._i18n.t("hub.ctx_clear_annotations"))] = self.borrar_anotaciones
        menu.addSeparator()
        acciones[menu.addAction(
            qta.icon("ph.trash", color=_p.danger),
            self._i18n.t("hub.ctx_remove"))] = self.delete_session_requested
        return menu, acciones


    def add_recent_folder(self, path: str) -> None:
        if not path:
            return
        settings = identidad.ajustes()
        recent = recientes.recientes(settings)
        recent = [p for p in recent if p != path]
        recent.insert(0, path)
        recent = recent[:self._MAX_RECENT]
        settings.setValue(self._RECENT_KEY, recent)
        self._refresh_recent_button()

    def _populate_recent_menu(self) -> None:
        self._recent_menu.clear()
        settings = identidad.ajustes()
        recent: list[str] = recientes.recientes(settings)
        if not recent:
            empty = self._recent_menu.addAction(self._i18n.t("hub.no_recent"))
            empty.setEnabled(False)
            return
        for path in recent:
            import os
            basename = os.path.basename(path) or path
            action = self._recent_menu.addAction(
                qta.icon("ph.folder", color=self._colors.muted),
                basename,
            )
            action.setToolTip(path)
            action.triggered.connect(
                lambda checked=None, p=path: self.load_folder_from_path.emit(p)
            )
        self._recent_menu.addSeparator()
        clear = self._recent_menu.addAction(self._i18n.t("hub.clear_recent"))
        clear.triggered.connect(self._clear_recent)

    def _clear_recent(self) -> None:
        settings = identidad.ajustes()
        settings.remove(self._RECENT_KEY)
        self._refresh_recent_button()

    def _refresh_recent_button(self) -> None:
        return


    def set_analisis(self, codigo: str) -> None:
        self._pintar_selector_analisis(codigo)

    def _pintar_selector_analisis(self, codigo: str) -> None:
        self._analisis_elegido = codigo
        clave = {"time_motion": "analisis.tm", "technical_tactical": "analisis.tt"}.get(
            codigo, "analisis.completo")
        self._etiqueta_analisis.setText(self._i18n.t(clave).capitalize())
        self._etiqueta_analisis.setVisible(bool(catalogo.activo().tiempo_movimiento()))

    def _build_lang_button_inline(self, brand_layout: QHBoxLayout) -> None:
        code = self._i18n.lang
        flag = self._i18n.LANG_FLAGS.get(code, "")
        abbr = code.upper()
        self._lang_btn = QPushButton(f"{flag}  {abbr}  ▾")
        self._lang_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._lang_btn.setMinimumHeight(Palette().medida_34)
        apariencia(self._lang_btn, 'project_hub_85')

        self._lang_menu = QMenu(self)
        apariencia(self._lang_menu, 'project_hub_86')
        for lang_code, lang_name in self._i18n.LANGS.items():
            f = self._i18n.LANG_FLAGS.get(lang_code, "")
            action = self._lang_menu.addAction(f"  {f}  {lang_name}")
            action.setCheckable(True)
            action.setChecked(lang_code == code)
            action.triggered.connect(
                lambda checked=False, c=lang_code: self._i18n.set_lang(c)
            )
        self._lang_btn.setMenu(self._lang_menu)

        brand_layout.addWidget(self._lang_btn)


    def _refresh_strings(self) -> None:
        self._title_label.setText(f"KARLOS <span style='color:{self._colors.muted}'>{catalogo.activo().nombre}</span>")
        self._btn_inicio.setText(self._i18n.t("analisis.inicio"))
        self._btn_inicio.setToolTip(self._i18n.t("analisis.inicio_tip"))
        self._pintar_selector_analisis(getattr(self, "_analisis_elegido", "complete"))

        self._load_btn.setText(self._i18n.t("hub.load_folder"))
        self._export_btn.setText(self._i18n.t("hub.export"))
        self._acc_export_todo.setText(self._i18n.t("hub.export_dataset"))
        self._acc_export_sel.setText(self._i18n.t("hub.export_selected"))

        self._search_input.setPlaceholderText(self._i18n.t("hub.search_placeholder"))

        self._update_summary_cards()

        self._refresh_table_headers()

        self._empty_heading.setText(self._i18n.t("hub.empty_heading"))
        self._empty_hint.setText(self._i18n.t("hub.empty_hint"))
        self._empty_formats.setText(self._i18n.t("hub.empty_formats"))


        if self._sessions:
            self.set_sessions(self._sessions)

        menu_idiomas = getattr(self, "_lang_menu", None)
        if menu_idiomas is None:
            return
        for lang_act in menu_idiomas.actions():
            for lang_code, lang_name in self._i18n.LANGS.items():
                flag = self._i18n.LANG_FLAGS.get(lang_code, "")
                if lang_act.text() == f"  {flag}  {lang_name}":
                    lang_act.setChecked(lang_code == code)

    def _refresh_table_headers(self) -> None:
        self._table.setHorizontalHeaderLabels([
            self._i18n.t("hub.col_id"),
            self._i18n.t("hub.col_video"),
            self._i18n.t("hub.col_athletes"),
            self._i18n.t("hub.col_category"),
            self._i18n.t("hub.col_duration"),
            self._i18n.t("hub.col_annotations"),
            self._i18n.t("hub.col_score"),
            self._i18n.t("hub.col_status"),
            self._i18n.t("hub.col_actions"),
        ])


    def _on_selection_changed(self) -> None:
        selected_rows = set(
            idx.row() for idx in self._table.selectedItems()
        )
        count = len(selected_rows)
        base_text = self._i18n.t("hub.export_selected")
        if count > 0:
            completed_count = sum(
                1 for r in selected_rows
                if 0 <= r < len(self._sessions)
                and self._sessions[r].annotations
            )
            self._acc_export_sel.setText(f"{base_text} ({completed_count})")
            self._acc_export_sel.setEnabled(completed_count > 0)
        else:
            self._acc_export_sel.setText(base_text)
            self._acc_export_sel.setEnabled(False)

    def _emit_export_selected(self) -> None:
        selected_rows = sorted(set(
            idx.row() for idx in self._table.selectedItems()
        ))
        if selected_rows:
            self.export_selected_requested.emit(selected_rows)


    def _on_round_combo_changed(self, index: int) -> None:
        if index >= 0:
            self.round_changed_requested.emit(index)

    def set_rounds(self, rounds: list[dict], active_index: int) -> None:
        self._round_combo.blockSignals(True)
        self._round_combo.clear()
        for rnd in rounds:
            self._round_combo.addItem(rnd.get("label", "Unknown"))
        if 0 <= active_index < len(rounds):
            self._round_combo.setCurrentIndex(active_index)
        self._round_combo.blockSignals(False)
