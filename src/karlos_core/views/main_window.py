from __future__ import annotations

from typing import Optional

from PySide6.QtCore import (
    QEasingCurve,
    QPropertyAnimation,
    Qt,
    Signal,
)
from PySide6.QtWidgets import (
    QGraphicsOpacityEffect,
    QDockWidget,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSplitter,
    QStatusBar,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from karlos_core.models.technique import AppColors, TaxonomyConfig
from karlos_core.views.annotation_panel import AnnotationPanelView
from karlos_core.views.annotations_table import AnnotationsTableView
from karlos_core.views.project_hub import ProjectHubView
from karlos_core.views.theme import (
    Palette,
    Spacing,
    Typography,
    build_global_qss,
    marca,
)
from karlos_core.views.video_panel import VideoPanelView
from karlos_core import catalogo, identidad

_LAYOUT_KEY = "main_window/layout_state"


class MainWindow(QMainWindow):
    def __init__(
        self,
        config: TaxonomyConfig,
        sport_meta: Optional[dict[str, str]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._colors = config.colors
        self._sport_meta = sport_meta or {}
        self._p = Palette.from_config(config.colors)

        edicion = identidad.en_marcha()
        sport_name = self._sport_meta.get("name", "")
        if sport_name and len(edicion.deportes) > 1:
            self.setWindowTitle(f"{edicion.nombre} v{edicion.version} — {sport_name}")
        else:
            self.setWindowTitle(f"{edicion.nombre} v{edicion.version}")

        from PySide6.QtGui import QGuiApplication
        screen = QGuiApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else None
        min_w, min_h = 1440, 860
        if avail is not None:
            min_w = min(min_w, int(avail.width() * 0.9))
            min_h = min(min_h, int(avail.height() * 0.9))
        self.setMinimumSize(min_w, min_h)
        self._small_screen = avail is not None and (
            avail.width() < 1440 or avail.height() < 900
        )

        self._toolbar_buttons: dict[str, QPushButton] = {}
        self._close_callback: callable | None = None

        self._apply_theme()
        self._build_stacked_widget()
        self._build_docks_and_statusbar()
        self.restore_layout()

        self.tech_dock.hide()
        self._log_splitter.setVisible(False)

    @property
    def colors(self) -> AppColors:
        return self._colors


    def _apply_theme(self) -> None:
        self.setStyleSheet(build_global_qss(self._p))


    def _build_stacked_widget(self) -> None:
        self._stack = QStackedWidget()
        self.setCentralWidget(self._stack)

        self.project_hub = ProjectHubView(
            colors=self._colors,
            sport_meta=self._sport_meta,
            parent=self,
        )
        self._stack.addWidget(self.project_hub)

        self._workspace_widget = QWidget()
        self._build_workspace(self._workspace_widget)
        self._stack.addWidget(self._workspace_widget)

        self.match_report = catalogo.activo().salidas().vista_informe(
            colors=self._colors,
            sport_meta=self._sport_meta,
            parent=self,
        )
        self._stack.addWidget(self.match_report)

        self._stack.setCurrentIndex(0)

    def _build_workspace(self, workspace: QWidget) -> None:
        c = self._colors

        ml = QVBoxLayout(workspace)
        ml.setContentsMargins(0, 0, 0, 0)
        ml.setSpacing(0)

        brand_bar = QWidget()
        p = self._p
        brand_bar.setStyleSheet(
            f"background:{p.surface_1};"
            f"border-bottom:1px solid {p.border_subtle};"
        )
        brand_bar.setFixedHeight(52)
        brand_layout = QHBoxLayout(brand_bar)
        brand_layout.setContentsMargins(12, 6, 12, 6)
        brand_layout.setSpacing(12)

        from karlos_core.utils.i18n import I18n
        i18n = I18n()
        back_btn = QPushButton(i18n.t("ws.back_btn"))
        back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        back_btn.setFixedHeight(32)
        back_btn.setStyleSheet(
            f"QPushButton{{"
            f"    background:{p.surface_2};"
            f"    color:{p.text_disabled};"
            f"    border:1px solid {p.border_default};"
            f"    border-radius:6px;"
            f"    padding:4px 14px;"
            f"    font-size:12px;"
            f"    font-weight:600;"
            f"}}"
            f"QPushButton:hover{{"
            f"    background:{p.surface_3};"
            f"    color:{p.text_primary};"
            f"    border:1px solid {p.border_hover};"
            f"}}"
        )
        back_btn.clicked.connect(self.navigate_to_hub)
        brand_layout.addWidget(back_btn)

        brand_layout.addStretch()

        import os as _os
        from karlos_core.utils.resource_path import resource_path
        logo_path = str(resource_path(
            "karlos_core", "assets", "logos", "karlitos.png"
        ))
        logo_container = QHBoxLayout()
        logo_container.setSpacing(10)

        logo_img = QLabel()
        if _os.path.exists(logo_path):
            from PySide6.QtGui import QPixmap
            pix = QPixmap(logo_path).scaled(
                36, 36,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            logo_img.setPixmap(pix)
        logo_img.setStyleSheet("background:transparent;border:none;")
        logo_container.addWidget(logo_img)

        slogans = QVBoxLayout()
        slogans.setSpacing(0)

        title_lbl = QLabel(marca(identidad.en_marcha().nombre, p.text_primary, p.accent))
        title_lbl.setTextFormat(Qt.TextFormat.RichText)
        title_lbl.setStyleSheet(
            "font-size:16px;font-weight:700;"
            "letter-spacing:1.5px;background:transparent;border:none;"
        )
        self._title_lbl = title_lbl
        slogans.addWidget(title_lbl)

        sport_name = self._sport_meta.get("name", "")
        subtitle_text = (i18n.t("deporte.descripcion", deporte=sport_name)
                         if sport_name else "Elite Combat Intelligence")
        subtitle_lbl = QLabel(subtitle_text)
        subtitle_lbl.setStyleSheet(
            f"color:{p.text_secondary};font-size:10px;font-weight:500;"
            "letter-spacing:0.8px;text-transform:uppercase;"
            "background:transparent;border:none;"
        )
        self._subtitle_lbl = subtitle_lbl
        self._subtitle_base = subtitle_text
        slogans.addWidget(subtitle_lbl)

        logo_container.addLayout(slogans)
        brand_layout.addLayout(logo_container)
        brand_layout.addStretch(1)
        self._brand_actions = QHBoxLayout()
        self._brand_actions.setSpacing(8)
        brand_layout.addLayout(self._brand_actions)
        self._brand_bar = brand_bar
        self._tb_layout = brand_layout
        ml.addWidget(brand_bar)

        self._action_bar_widget = QWidget()
        self._action_bar = QHBoxLayout(self._action_bar_widget)
        self._action_bar.setContentsMargins(10, 6, 10, 6)
        self._action_bar.setSpacing(8)
        self._action_bar.addStretch()
        ml.addWidget(self._action_bar_widget)
        self._botones_barra: list = []
        self._modo_pro = False

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet(f"color:{p.border_subtle};")
        self._sep_barra = sep
        ml.addWidget(sep)

        self.table_view = AnnotationsTableView(c)
        self._crear_ventana_registro()

        self._log_splitter = QSplitter(Qt.Orientation.Vertical)
        self._log_splitter.setObjectName("LogSplitter")
        self._log_splitter.setStyleSheet(
            f"QSplitter::handle{{"
            f"background:{p.border_subtle};"
            "height:8px;"
            "margin:0 4px;"
            "}"
            "QSplitter::handle:hover{"
            f"background:{p.accent};"
            "}"
        )
        self._log_splitter.setChildrenCollapsible(True)

        video_widget = QWidget()
        video_wrapper = QVBoxLayout(video_widget)
        video_wrapper.setContentsMargins(4, 2, 4, 2)
        self.video_panel = VideoPanelView(c, self._config.video)
        from karlos_core.views.guided_panel import GuidedPanel
        self.guided_panel = GuidedPanel(c)
        video_wrapper.addWidget(self.video_panel, stretch=1)

        self._log_splitter.addWidget(video_widget)
        ml.addWidget(self._log_splitter, stretch=1)

    def _build_docks_and_statusbar(self) -> None:
        c = self._colors
        p = self._p

        from karlos_core.utils.i18n import I18n
        self._i18n = I18n()

        self.annotation_panel = AnnotationPanelView(
            self._config, sport_id=self._sport_meta.get("id", "")
        )
        self.annotation_panel.setMinimumWidth(240)

        from karlos_core.views.log_compacto import LogCompacto
        self.log_compacto = LogCompacto(c)

        self._tech_splitter = QSplitter(Qt.Orientation.Vertical)
        self._tech_splitter.setObjectName("TechSplitter")
        self._tech_splitter.setStyleSheet(
            f"QSplitter::handle{{background:{p.border_subtle};height:6px;margin:0 4px;}}"
            f"QSplitter::handle:hover{{background:{p.accent};}}")
        self._tech_splitter.addWidget(self.annotation_panel)
        self._tech_splitter.addWidget(self.guided_panel)
        self.guided_panel.visibilidad_cambio.connect(
            lambda _v: self.ajustar_columna())
        from karlos_core.views.panel_fases import PanelFases
        self.panel_fases = PanelFases(c)
        self.panel_fases.setVisible(False)
        self._tech_splitter.addWidget(self.panel_fases)
        self._tech_splitter.addWidget(self.log_compacto)
        self._tech_splitter.setStretchFactor(0, 2)
        self._tech_splitter.setStretchFactor(1, 0)
        self._tech_splitter.setStretchFactor(2, 2)
        self._tech_splitter.setStretchFactor(3, 3)
        self._tech_splitter.setCollapsible(1, False)
        self._restore_splitter_sizes()

        self.tech_dock = QDockWidget(self._i18n.t("ws.tech_dock"), self)
        self.tech_dock.setObjectName("Dock_Techniques")
        self.tech_dock.setWidget(self._tech_splitter)
        self.tech_dock.setMinimumWidth(260)
        self.tech_dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable
            | QDockWidget.DockWidgetFeature.DockWidgetFloatable
            | QDockWidget.DockWidgetFeature.DockWidgetClosable
        )
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.tech_dock)


        self.setDockNestingEnabled(True)
        self.setDockOptions(
            QMainWindow.DockOption.AnimatedDocks
            | QMainWindow.DockOption.AllowTabbedDocks
            | QMainWindow.DockOption.AllowNestedDocks
            | QMainWindow.DockOption.VerticalTabs
            | QMainWindow.DockOption.GroupedDragging
        )

        view_menu = self.menuBar().addMenu(self._i18n.t("menu.view"))
        view_menu.setObjectName("view_menu")
        self._view_menu = view_menu
        view_menu.addAction(self.tech_dock.toggleViewAction())
        view_menu.addSeparator()
        reset_action = view_menu.addAction(self._i18n.t("menu.reset_layout"))
        reset_action.setObjectName("reset_layout")
        reset_action.triggered.connect(self.reset_layout)

        self._status_bar = QStatusBar()
        self._status_bar.setStyleSheet(f"color:{p.text_secondary};font-size:11px;")
        self.setStatusBar(self._status_bar)
        self._status_bar.showMessage(self._i18n.t("ws.workflow_hint"))

        self._lbl_pending = QLabel("")
        self._lbl_pending.setStyleSheet(
            f"color:{p.accent};font-weight:bold;font-size:12px;"
        )
        self._status_bar.addPermanentWidget(self._lbl_pending)


    def navigate_to_hub(self) -> None:
        self._animate_to(0)

    def navigate_to_workspace(self) -> None:
        self._animate_to(1)

    def navigate_to_report(self) -> None:
        self._animate_to(2)

    def _animate_to(self, target_idx: int) -> None:
        if target_idx == self._stack.currentIndex():
            return
        current_widget = self._stack.currentWidget()
        target_widget = self._stack.widget(target_idx)
        if current_widget is None or target_widget is None:
            self._stack.setCurrentIndex(target_idx)
            return

        duration = 180

        out_opacity = QGraphicsOpacityEffect()
        current_widget.setGraphicsEffect(out_opacity)
        out_anim = QPropertyAnimation(out_opacity, b"opacity")
        out_anim.setDuration(duration)
        out_anim.setStartValue(1.0)
        out_anim.setEndValue(0.0)
        out_anim.setEasingCurve(QEasingCurve.Type.InOutQuad)

        in_opacity = QGraphicsOpacityEffect()
        in_opacity.setOpacity(0.0)
        target_widget.setGraphicsEffect(in_opacity)
        self._stack.setCurrentIndex(target_idx)

        in_anim = QPropertyAnimation(in_opacity, b"opacity")
        in_anim.setDuration(duration)
        in_anim.setStartValue(0.0)
        in_anim.setEndValue(1.0)
        in_anim.setEasingCurve(QEasingCurve.Type.InOutQuad)

        def _cleanup() -> None:
            current_widget.setGraphicsEffect(None)
            target_widget.setGraphicsEffect(None)

        in_anim.finished.connect(_cleanup)
        out_anim.start()
        in_anim.start()

    def set_pro_branding(self, activo: bool, analisis: str = "complete") -> None:
        p = self._p
        if activo:
            clave = {"time_motion": "analisis.tm", "technical_tactical": "analisis.tt"}.get(
                analisis, "analisis.completo")
            self._subtitle_lbl.setText(self._i18n.t(clave).upper())
            self._subtitle_lbl.setStyleSheet(
                f"color:{self._colors.yellow};font-size:10px;font-weight:700;"
                "letter-spacing:0.8px;background:transparent;border:none;")
        else:
            self._subtitle_lbl.setText(self._subtitle_base)
            self._subtitle_lbl.setStyleSheet(
                f"color:{p.text_secondary};font-size:10px;font-weight:500;"
                "letter-spacing:0.8px;text-transform:uppercase;"
                "background:transparent;border:none;")

    def set_pass_mode(self, modo: str) -> None:
        return

    def animate_focus_mode(self, enable: bool) -> None:
        widgets: list[QWidget | QDockWidget | QSplitter] = [
            self.tech_dock,
            self._log_splitter,
        ]
        menu = self.menuBar()
        if menu is not None:
            widgets.append(menu)

        duration = 180

        for w in widgets:
            if w is None:
                continue

            if enable:
                if not w.isVisible():
                    continue
                effect = QGraphicsOpacityEffect()
                w.setGraphicsEffect(effect)
                anim = QPropertyAnimation(effect, b"opacity")
                anim.setDuration(duration)
                anim.setStartValue(1.0)
                anim.setEndValue(0.0)
                anim.setEasingCurve(QEasingCurve.Type.InOutQuad)
                anim.finished.connect(
                    lambda widget=w: (
                        widget.hide(),
                        widget.setGraphicsEffect(None),
                    )
                )
                anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
            else:
                w.setGraphicsEffect(None)
                w.show()
                effect = QGraphicsOpacityEffect()
                effect.setOpacity(0.0)
                w.setGraphicsEffect(effect)
                anim = QPropertyAnimation(effect, b"opacity")
                anim.setDuration(duration)
                anim.setStartValue(0.0)
                anim.setEndValue(1.0)
                anim.setEasingCurve(QEasingCurve.Type.InOutQuad)
                anim.finished.connect(
                    lambda widget=w: widget.setGraphicsEffect(None)
                )
                anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)


    def mostrar_panel_fases(self, visible: bool) -> None:
        if visible == self.panel_fases.isVisibleTo(self.panel_fases.parentWidget()):
            return
        self.annotation_panel.setVisible(True)
        self.annotation_panel.solo_atletas(visible)
        self.panel_fases.setVisible(visible)
        self.log_compacto.setVisible(True)
        if visible:
            self.guided_panel.setVisible(False)
        if getattr(self, "_modo_pro", False):
            self.ajustar_columna()
        else:
            self._restore_splitter_sizes()

    def add_toolbar_button(
        self, text: str, callback, object_name: str = "",
    ) -> QPushButton:
        p = self._p
        btn = QPushButton(text)
        btn.setMinimumHeight(34)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setStyleSheet(
            f"QPushButton{{background:{p.surface_2};color:{p.text_primary};"
            f"border:1px solid {p.border_default};border-radius:6px;"
            f"padding:5px 16px;font-size:12px;font-weight:600;}}"
            f"QPushButton:hover{{background:{p.surface_3};"
            f"border:1px solid {p.border_hover};}}"
            f"QPushButton:disabled{{color:{p.text_disabled};background:{p.bg_root};}}"
        )
        if object_name:
            btn.setObjectName(object_name)
            self._toolbar_buttons[object_name] = btn
        btn.clicked.connect(callback)
        self._action_bar.insertWidget(self._action_bar.count() - 1, btn)
        self._botones_barra.append(btn)
        if getattr(self, "_modo_pro", False):
            self._colocar_botones(True)
        return btn


    def set_pending_text(self, text: str) -> None:
        self._lbl_pending.setText(text)

    def traducir_teclas(self, mensaje: str) -> str:
        return mensaje

    def set_status_message(self, message: str) -> None:
        self._status_bar.showMessage(self.traducir_teclas(message))

    def set_status_state(self, color: str, message: str) -> None:
        self._status_bar.setStyleSheet(f"color:{color};font-size:11px;")
        self._status_bar.showMessage(self.traducir_teclas(message))

    def update_start_button_style(self, active: bool) -> None:
        btn = self._toolbar_buttons.get("btnStart")
        if btn is None:
            return
        p = self._p
        if active:
            btn.setStyleSheet(
                f"QPushButton{{background:transparent;color:{p.success};"
                f"border:1px solid {p.success};border-radius:6px;"
                f"padding:6px 14px;font-size:12px;font-weight:600;}}"
                f"QPushButton:hover{{background:rgba(35,134,54,0.12);}}"
            )
        else:
            btn.setStyleSheet(
                f"QPushButton{{background:{p.surface_2};color:{p.text_primary};"
                f"border:1px solid {p.border_default};border-radius:6px;"
                f"padding:6px 14px;font-size:12px;font-weight:600;}}"
                f"QPushButton:hover{{background:{p.surface_3};}}"
            )

    def update_end_button_style(self, enabled: bool) -> None:
        btn = self._toolbar_buttons.get("btnEnd")
        if btn is None:
            return
        p = self._p
        btn.setEnabled(enabled)
        if enabled:
            btn.setStyleSheet(
                f"QPushButton{{background:transparent;color:{p.danger};"
                f"border:1px solid {p.danger};border-radius:6px;"
                f"padding:6px 14px;font-size:12px;font-weight:600;}}"
                f"QPushButton:hover{{background:rgba(229,83,75,0.12);}}"
            )
        else:
            btn.setStyleSheet(
                f"QPushButton{{background:{p.bg_root};color:{p.text_disabled};"
                f"border:1px solid {p.border_default};border-radius:6px;"
                f"padding:6px 14px;font-size:12px;font-weight:600;}}"
            )


    def save_layout(self) -> None:
        settings = identidad.ajustes()
        settings.setValue(_LAYOUT_KEY, self.saveState())
        settings.setValue("main_window/geometry", self.saveGeometry())

    def restore_layout(self) -> None:
        settings = identidad.ajustes()
        state = settings.value(_LAYOUT_KEY)
        geometry = settings.value("main_window/geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)
        if state is not None:
            self.restoreState(state)

        from PySide6.QtGui import QGuiApplication
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            geo = self.geometry()
            if (
                geo.width() > avail.width()
                or geo.height() > avail.height()
                or not avail.intersects(geo)
            ):
                w = min(geo.width(), avail.width())
                h = min(geo.height(), avail.height())
                self.resize(w, h)
                self.move(
                    avail.x() + (avail.width() - w) // 2,
                    avail.y() + (avail.height() - h) // 2,
                )

    def _on_language_changed(self) -> None:
        self.tech_dock.setWindowTitle(self._i18n.t("ws.tech_dock"))

        view_menu = self._view_menu
        if view_menu is not None:
            view_menu.setTitle(self._i18n.t("menu.view"))
            for act in view_menu.actions():
                if act.objectName() == "reset_layout":
                    act.setText(self._i18n.t("menu.reset_layout"))

            lang_menu = view_menu.findChild(type(view_menu), "lang_submenu")
            if lang_menu is not None:
                lang_menu.setTitle(self._i18n.t("menu.language"))
                for lang_act in lang_menu.actions():
                    for code, name in self._i18n.LANGS.items():
                        if lang_act.text() == name:
                            lang_act.setChecked(code == self._i18n.lang)

    def reset_layout(self) -> None:
        self.tech_dock.setFloating(False)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.tech_dock)
        self.tech_dock.show()
        self._log_splitter.setSizes([500, 200])
        self._log_splitter.setVisible(True)


    def _save_splitter_sizes(self) -> None:
        splitter = getattr(self, "_tech_splitter", None)
        if splitter is None:
            return
        sizes = splitter.sizes()
        if len(sizes) == 4 and sum(sizes) > 0 and not self.panel_fases.isVisible():
            settings = identidad.ajustes()
            settings.setValue("tech_splitter/sizes", [sizes[0], sizes[1], sizes[3]])

    def _restore_splitter_sizes(self) -> None:
        settings = identidad.ajustes()
        stored = settings.value("tech_splitter/sizes")
        if stored is not None and len(stored) == 3:
            a, b, c = (int(v) for v in stored)
            self._tech_splitter.setSizes([a, b, 0, c])
        else:
            self._tech_splitter.setSizes([180, 300, 0, 260])

    def _crear_ventana_registro(self) -> None:
        from PySide6.QtWidgets import QDialog, QVBoxLayout as _VB
        from karlos_core.utils.i18n import I18n
        self.log_dialog = QDialog(self)
        self.log_dialog.setWindowTitle(I18n().t("ws.ann_log"))
        self.log_dialog.resize(1100, 520)
        lay = _VB(self.log_dialog)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.addWidget(self.table_view)

    def aplicar_modo(self, pro: bool) -> None:
        self._modo_pro = pro
        self.tech_dock.setWindowTitle(
            self._i18n.t("pro.registro") if pro else self._i18n.t("ws.tech_dock"))
        self._colocar_botones(pro)
        self._repartir_panel(pro)
        self.log_compacto.setVisible(pro)
        self.video_panel.aplicar_modo(pro)
        if pro:
            if self.table_view.parent() is not self.log_dialog:
                self.log_dialog.layout().addWidget(self.table_view)
        else:
            self.log_dialog.hide()
            if self.table_view.parent() is not self._log_splitter:
                self._log_splitter.addWidget(self.table_view)
                self._log_splitter.setSizes([560, 220])
            self.table_view.show()

    def _repartir_panel(self, pro: bool) -> None:
        self.annotation_panel.mostrar_tecnicas(not pro)
        if pro:
            alto = self.annotation_panel.alto_minimo_pro()
            self.annotation_panel.setMaximumHeight(alto)
            self._tech_splitter.setStretchFactor(0, 0)
            self._tech_splitter.setStretchFactor(3, 1)
            self.ajustar_columna()
        else:
            self.annotation_panel.setMaximumHeight(16777215)
            self._tech_splitter.setStretchFactor(0, 2)
            self._tech_splitter.setStretchFactor(3, 3)

    def ajustar_columna(self) -> None:
        if not getattr(self, "_modo_pro", False):
            return
        sp = self._tech_splitter
        if self.panel_fases.isVisibleTo(self.panel_fases.parentWidget()):
            total = max(sp.height(), 600)
            atletas = 40
            arriba = min(330, total // 2)
            sp.setSizes([atletas, 0, arriba, total - arriba - atletas])
            return
        arriba = self.annotation_panel.maximumHeight()
        medio = (max(self.guided_panel.sizeHint().height(),
                     self.guided_panel.minimumSizeHint().height())
                 if self.guided_panel.isVisibleTo(self.guided_panel.parentWidget()) else 0)
        total = max(sp.height(), arriba + medio + 120)
        sp.setSizes([arriba, medio, 0, max(80, total - arriba - medio)])

    def _colocar_botones(self, pro: bool) -> None:
        destino = self._brand_actions if pro else self._action_bar
        for btn in getattr(self, "_botones_barra", []):
            if btn.parent() is not None:
                btn.setParent(None)
            if destino is self._action_bar:
                destino.insertWidget(destino.count() - 1, btn)
            else:
                destino.addWidget(btn)
            btn.setVisible(not bool(btn.property("oculto")))
        hay = bool(getattr(self, "_botones_barra", []))
        self._action_bar_widget.setVisible(not pro and hay)
        self._sep_barra.setVisible(not pro)
        self._brand_bar.setFixedHeight(46 if pro else 52)

    def abrir_registro_completo(self) -> None:
        self.log_dialog.show()
        self.log_dialog.raise_()
        self.log_dialog.activateWindow()


    def closeEvent(self, event) -> None:
        self._save_splitter_sizes()
        self.save_layout()
        if self._close_callback:
            self._close_callback()
        super().closeEvent(event)
