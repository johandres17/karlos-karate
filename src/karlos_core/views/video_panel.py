from __future__ import annotations

from karlos_core.views.componentes import apariencia

from typing import Optional

import cv2
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QImage, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from karlos_core import catalogo
from karlos_core.formato import COMPETIDORES
from karlos_core.models.technique import AppColors, VideoConfig
from karlos_core.views.timeline_overlay import TimelineOverlay, ReglaTimeline
from karlos_core.views.zoom_bar import ZoomBar
from karlos_core.views.theme import Palette, Typography
from karlos_core.views.componentes import boton, tecla, clase

class PantallaVideo(QLabel):
    def __init__(self, texto):
        super().__init__(texto)
        self._imagen = None
        self._recorte = QPainterPath()
        self._origen = QPointF()

    def setPixmap(self, imagen):
        super().setPixmap(imagen)
        self._imagen = imagen
        self._preparar_recorte()
        self.update()

    def _preparar_recorte(self):
        if self._imagen is None:
            return
        tamano = self._imagen.deviceIndependentSize()
        self._origen = QPointF((self.width() - tamano.width()) / 2,
                               (self.height() - tamano.height()) / 2)
        self._recorte = QPainterPath()
        self._recorte.addRoundedRect(QRectF(self._origen, tamano),
                                    Palette().radius_video, Palette().radius_video)

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._preparar_recorte()

    def paintEvent(self, evento):
        if self._imagen is None:
            super().paintEvent(evento)
            return
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        pintor.setClipPath(self._recorte)
        pintor.drawPixmap(self._origen, self._imagen)


class VideoPanelView(QWidget):
    play_toggled = Signal()
    speed_changed = Signal(float)
    volume_changed = Signal(float)
    mute_toggled = Signal(bool)
    slider_moved = Signal(int)
    step_requested = Signal(int)
    mark_start_requested = Signal()
    mark_end_requested = Signal()
    fight_start_requested = Signal()
    fight_end_requested = Signal()
    wheel_scrolled = Signal(int, bool, bool)

    def __init__(
        self, colors: AppColors, video_config: VideoConfig,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        from karlos_core.utils.i18n import I18n
        self._i18n = I18n()
        self._colors = colors
        self._modo_pro = False
        self._video_config = video_config
        self._hud_recording: bool = False
        self._hud_athlete: str = ""
        self._hud_start_frame: int = 0
        self._muted: bool = False
        self._build()

    def _build(self) -> None:
        import qtawesome as qta
        from PySide6.QtCore import QSize
        from PySide6.QtWidgets import QSizePolicy
        from karlos_core.views.contador_faltas import ContadorFaltas
        c, p = self._colors, Palette()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 0, 4, 0)
        lay.setSpacing(0)
        self._video_container = QFrame()
        self._video_container.setObjectName("videoContainer")
        self._video_container.setObjectName('videoContainer')
        vc = QVBoxLayout(self._video_container)
        vc.setContentsMargins(4, 4, 4, 4)
        self.display = PantallaVideo(self._i18n.t("video.open_prompt"))
        self.display.setAlignment(Qt.AlignCenter)
        self.display.setMinimumSize(480, 270)
        self.display.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.display.setObjectName('pantallaVideo')
        vc.addWidget(self.display)
        self._borde_video = QFrame(self._video_container)
        self._borde_video.setObjectName('bordeVideo')
        self._borde_video.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._borde_video.hide()
        self.display.installEventFilter(self)
        lay.addWidget(self._video_container, 1)
        lay.addSpacing(p.space_4)
        self._pila_clasica = QWidget(self)
        self._pila_clasica.setLayout(QVBoxLayout())
        self._pila_clasica.hide()
        self._franja = QWidget(self)
        self._franja.hide()
        self.slider = QSlider(Qt.Horizontal, self)
        self.slider.setRange(0, 0)
        self.slider.valueChanged.connect(self.slider_moved.emit)
        self.slider.hide()
        self.timeline = TimelineOverlay()
        self.timeline.seek_requested.connect(self.slider_moved.emit)
        self.timeline.regla = ReglaTimeline(self.timeline)
        lay.addWidget(self.timeline)
        lay.addWidget(self.timeline.regla)
        self.zoom_bar = ZoomBar(c)
        self.zoom_bar.hide()
        lay.addWidget(self.zoom_bar)
        self._transporte = QFrame()
        self._transporte.setObjectName("transporte")
        self._transporte.setFixedHeight(p.transport_height)
        self._transporte.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self._transporte.setObjectName('transporte')
        ctrl = QHBoxLayout(self._transporte)
        self._ctrl = ctrl
        ctrl.setContentsMargins(0, 0, 0, 0)
        ctrl.setSpacing(8)
        self.btn_anterior = self._flat_btn("", c.muted, lambda: self.step_requested.emit(-1))
        self.btn_siguiente = self._flat_btn("", c.muted, lambda: self.step_requested.emit(1))
        for boton, icono, clave in ((self.btn_anterior, "ph.caret-left", "video.fotograma_anterior"),
                                   (self.btn_siguiente, "ph.caret-right", "video.fotograma_siguiente")):
            boton.setFixedSize(32, 32)
            boton.setIcon(qta.icon(icono, color=p.text_secondary))
            boton.setIconSize(QSize(16, 16))
            boton.setToolTip(self._i18n.t(clave) + (" (← / J)" if boton is self.btn_anterior else " (→ / L)"))
            boton.setAccessibleName(self._i18n.t(clave))
        self.btn_play = self._flat_btn("", c.text, self.play_toggled.emit)
        self.btn_play.setFixedSize(36, 36)
        self.btn_play.setObjectName('reproducir')
        for boton in (self.btn_anterior, self.btn_play, self.btn_siguiente):
            ctrl.addWidget(boton)
        self._fight_timer = QLabel("00:00")
        self._fight_timer.setFont(Typography.numerica())
        self._fight_timer.setObjectName('relojCombate')
        ctrl.addWidget(self._fight_timer, 0, Qt.AlignBaseline)
        self.lbl_info = QLabel("")
        self.lbl_info.setFont(Typography.numerica())
        self.lbl_info.setObjectName('infoVideo')
        ctrl.addWidget(self.lbl_info, 0, Qt.AlignBaseline)
        ctrl.addStretch(1)
        self.btn_fight_start = self._outline_btn(self._i18n.t("video.fight_start"), p.positive, self.fight_start_requested.emit)
        self.btn_fight_end = self._outline_btn(self._i18n.t("video.fight_end"), p.aka, self.fight_end_requested.emit)
        self.btn_mark_start = self._mark_btn_compact(self._i18n.t("video.mark_start"), p.aka, self.mark_start_requested.emit)
        self.btn_mark_end = self._mark_btn_compact(self._i18n.t("video.mark_end"), p.ao, self.mark_end_requested.emit)
        for boton in (self.btn_fight_start, self.btn_fight_end, self.btn_mark_start, self.btn_mark_end):
            ctrl.addWidget(boton)
        self.lbl_fight = QLabel("F: --")
        self.lbl_marks = QLabel("--")
        for etiqueta in (self.lbl_fight, self.lbl_marks):
            etiqueta.setFont(Typography.numerica())
            apariencia(etiqueta, 'video_panel_99')
            ctrl.addWidget(etiqueta)
        ctrl.addStretch(1)
        self.lbl_pass = QLabel("")
        self._round_label = QLabel("")
        for etiqueta in (self.lbl_pass, self._round_label):
            etiqueta.setFont(Typography.numerica())
            etiqueta.setObjectName('pasadaVideo' if etiqueta is self.lbl_pass else 'asaltoVideo')
            ctrl.addWidget(etiqueta)
        self._live_stats = QLabel("")
        self._live_stats.setFont(Typography.numerica())
        self._live_stats.setObjectName('marcadorVideo')
        ctrl.addWidget(self._live_stats)
        self.contador_faltas = ContadorFaltas(c)
        self.contador_faltas.hide()
        ctrl.addWidget(self.contador_faltas)
        self.cmb_speed = QComboBox()
        self.cmb_speed.addItems([rotulo.replace("x", "×") for rotulo in self._video_config.speed_labels])
        self.cmb_speed.setCurrentIndex(self._video_config.default_speed_index)
        self.cmb_speed.setFont(Typography.numerica())
        self.cmb_speed.setFixedSize(48, 30)
        self.cmb_speed.setObjectName('velocidadVideo')
        self.cmb_speed.currentIndexChanged.connect(self._on_speed_change)
        ctrl.addWidget(self.cmb_speed)
        self.btn_mute = self._flat_btn("", c.muted, self._on_mute_clicked)
        self.btn_mute.setFixedSize(32, 32)
        self._icono_sonido(False)
        self.btn_mute.setToolTip(self._i18n.t("video.mute"))
        self.btn_mute.installEventFilter(self)
        ctrl.addWidget(self.btn_mute)
        self.sld_volume = QSlider(Qt.Horizontal)
        self.sld_volume.setRange(0, 100)
        self.sld_volume.setValue(80)
        self.sld_volume.setFixedWidth(72)
        self.sld_volume.setMinimumHeight(28)
        self.sld_volume.setToolTip(self._i18n.t("video.volume"))
        self.sld_volume.setObjectName('volumenVideo')
        self.sld_volume.valueChanged.connect(self._on_volume_change)
        self.sld_volume.installEventFilter(self)
        ctrl.addWidget(self.sld_volume)
        from PySide6.QtCore import QTimer
        self._ajuste_controles = QTimer(self)
        self._ajuste_controles.setSingleShot(True)
        self._ajuste_controles.timeout.connect(self._ajustar_volumen)
        self._transporte.installEventFilter(self)
        self._volumen_flotante = False
        self._volumen_hover = False
        lay.addWidget(self._transporte)
        from karlos_core.views.animaciones import animar_control
        for nombre, (tecla_marca, _) in self._TECLAS.items():
            animar_control(getattr(self, nombre), tecla_marca)
        self._rotular_teclas(False)
        self.update_play_button(False)

    _TECLAS = {
        "btn_mark_start":  ("I", "I"),
        "btn_mark_end":    ("O", "O"),
        "btn_fight_start": ("F", "F"),
        "btn_fight_end":   ("G", "G"),
    }

    def _rotular_teclas(self, pro: bool) -> None:
        import re
        for nombre, (clasico, asistido) in self._TECLAS.items():
            btn = getattr(self, nombre, None)
            if btn is None:
                continue
            base = re.sub(r"\s*\[[^\]]*\]\s*$", "", btn.text()).strip()
            btn.setText(base.capitalize())
            btn.setFixedHeight(30)
            if btn.layout() is None:
                interior = QHBoxLayout(btn)
                interior.setContentsMargins(Palette().space_8, Palette().medida_0, Palette().space_8, Palette().medida_0)
                keycap = tecla(asistido if pro else clasico)
                keycap.setAttribute(Qt.WA_TransparentForMouseEvents)
                interior.addWidget(keycap)
                interior.addStretch()
                clase(btn, 'clase', 'marca')
            btn.setMinimumWidth(btn.sizeHint().width())
            btn.setToolTip(base + f' ({asistido if pro else clasico})')

    def aplicar_modo(self, pro: bool) -> None:
        self._modo_pro = pro
        self.update_play_button(False)
        self._rotular_teclas(pro)
        self.contador_faltas.setVisible(True)

    def _estilo_reloj(self, pro: bool) -> str:
        c = self._colors
        tam = f"{Palette().size_numeric}px"
        return (f"color:{c.text};font-size:{tam};font-weight:600;"
                "background:transparent;border:none;")

    def _estilo_asalto(self, pro: bool) -> str:
        c = self._colors
        tam = f"{Palette().medida_11}px" if pro else f"{Palette().medida_14}px"
        return (f"color:{Palette().text_tertiary};font-size:{tam};font-weight:600;"
                "background:transparent;border:none;")

    def _estilo_recuento(self, pro: bool) -> str:
        c = self._colors
        p = Palette.from_config(c)
        return (f"font-size:{p.space_16}px;font-weight:600;"
                "background:transparent;border:none;padding:0;")

    def show_zoom(self, visible: bool) -> None:
        self.zoom_bar.setVisible(visible)
        self.timeline._zoom_visible = visible
        self.timeline.update()

    def set_zoom_video(self, total: int, fps: float) -> None:
        self.zoom_bar.set_video(total, fps)

    def set_zoom_atleta(self, atleta: str) -> None:
        self.zoom_bar.set_atleta(atleta)
        if self._hud_recording:
            self.set_hud_state(True, atleta, self._hud_start_frame)

    def set_zoom_frame(self, frame: int) -> None:
        self.zoom_bar.set_frame(frame)

    def set_zoom_anotadas(self, tramos) -> None:
        self.zoom_bar.set_anotadas(tramos)
        self.zoom_bar.set_eventos(self.timeline._records)

    def set_zoom_marcas(self, inicio, fin) -> None:
        self.zoom_bar.set_marcas(inicio, fin)


    def set_hud_state(self, recording: bool, athlete: str, start_frame: int) -> None:
        cambio = recording != self._hud_recording or athlete != self._hud_athlete
        self._hud_recording = recording
        self._hud_athlete = athlete
        self._hud_start_frame = start_frame
        self.zoom_bar._pendiente = recording
        self.zoom_bar.update()
        self._actualizar_borde()
        if cambio:
            self._estilo_marcas(recording)


    def update_faltas(self, aka: int, ao: int) -> None:
        self.contador_faltas.set_faltas(aka, ao)

    def update_live_stats(self, aka: int, ao: int, total: int, elapsed_s: float) -> None:
        if self._modo_pro:
            c = self._colors
            self._live_stats.setTextFormat(Qt.TextFormat.RichText)
            self._live_stats.setText(
                f"<span style='color:{c.aka};font-weight:600'>{aka}</span>"
                f"<span style='color:{c.muted}'>&nbsp;–&nbsp;</span>"
                f"<span style='color:{c.ao};font-weight:600'>{ao}</span>")
            a, b = (catalogo.etiqueta(c) for c in COMPETIDORES)
            self._live_stats.setToolTip(
                f"{a} {aka} · {b} {ao} · " + self._i18n.t("video.acciones_anotadas", n=str(total)))
        else:
            a, b = (catalogo.etiqueta(c) for c in COMPETIDORES)
            self._live_stats.setText(self._i18n.t(
                "video.live_stats", a=a, b=b, aka=str(aka), ao=str(ao),
                total=str(total), elapsed=f"{elapsed_s:.1f}"))


    def eventFilter(self, obj, event):
        from PySide6.QtCore import QEvent, QTimer
        if obj is getattr(self, '_transporte', None) and event.type() == QEvent.LayoutRequest:
            if not self._ajuste_controles.isActive():
                self._ajuste_controles.start(0)
        if obj in (getattr(self, "btn_mute", None), getattr(self, "sld_volume", None)) and getattr(self, "_volumen_flotante", False):
            if event.type() == QEvent.Enter:
                from PySide6.QtCore import QPoint
                self.sld_volume.move(self.btn_mute.mapToGlobal(QPoint(-40, 32)))
                self.sld_volume.show()
            elif event.type() == QEvent.Leave:
                from PySide6.QtCore import QTimer
                QTimer.singleShot(120, self._ocultar_volumen)
        if obj is self.display and event.type() == QEvent.Resize:
            ultimo = getattr(self, "_ultimo_bgr", None)
            if ultimo is not None:
                self.update_frame_display(ultimo)
        return super().eventFilter(obj, event)

    def _densidad_de_pantalla(self) -> float:
        return float(self.display.devicePixelRatioF() or 1.0)

    def _pixmap_para_pantalla(self, bgr: np.ndarray) -> QPixmap:
        h, w = bgr.shape[:2]
        dpr = self._densidad_de_pantalla()
        ancho = max(1, int(self.display.width() * dpr))
        alto = max(1, int(self.display.height() * dpr))
        escala = min(ancho / w, alto / h)
        nw, nh = max(1, round(w * escala)), max(1, round(h * escala))
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        if (nw, nh) != (w, h):
            rgb = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_AREA
                             if escala < 1 else cv2.INTER_CUBIC)
        rgb = np.ascontiguousarray(rgb)
        qimg = QImage(rgb.data, nw, nh, nw * 3, QImage.Format_RGB888)
        pix = QPixmap.fromImage(qimg)
        pix.setDevicePixelRatio(dpr)
        return pix

    def update_frame_display(self, bgr: np.ndarray, current_frame: int = -1) -> None:
        self._ultimo_bgr = bgr
        self.display.setPixmap(self._pixmap_para_pantalla(bgr))
        self._alinear_pistas()
        self._actualizar_borde()

    def _alinear_pistas(self):
        margen = max(4, round(self.display._origen.x()) + 4)
        self.timeline.PADDING_H = margen
        self.timeline.regla.layout().setContentsMargins(margen, 0, margen, 0)
        self.zoom_bar._margen = margen
        self.timeline.update()
        self.zoom_bar.update()

    def _actualizar_borde(self) -> None:
        imagen = self.display._imagen
        if imagen is None or not self._hud_recording:
            self._borde_video.hide()
            return
        from PySide6.QtCore import QPoint
        origen = self.display.mapTo(self._video_container, QPoint())
        caja = QRectF(QPointF(origen) + self.display._origen, imagen.deviceIndependentSize())
        self._borde_video.setGeometry(caja.adjusted(-3, -3, 3, 3).toAlignedRect())
        p = Palette()
        color = p.aka if self._hud_athlete == "AKA" else p.ao
        clase(self._borde_video, 'atleta', self._hud_athlete)
        self._borde_video.show()
        self._borde_video.raise_()

    def _estilo_marcas(self, pendiente):
        clase(self.btn_mark_start, 'pendiente', pendiente)

    def update_info_label(self, frame_idx: int, total: int, fps: float) -> None:
        seg = frame_idx / fps if fps > 0 else 0.0
        if self._modo_pro:
            self.lbl_info.setText(
                f"f{frame_idx}  ·  {int(seg) // 60}:{seg % 60:04.1f}")
        else:
            self.lbl_info.setText(f"F:{frame_idx}/{total}  {seg:.3f}s  {fps:.1f}FPS")
        self._fight_timer.setToolTip(self.lbl_info.text())
        self.timeline._fps = fps
        self.timeline.regla.actualizar()
        self.lbl_info.setToolTip(
            self._i18n.t("video.info_tooltip", n=str(frame_idx), total=str(total),
                         seg=f"{seg:.3f}", fps=f"{fps:.2f}"))

    def update_slider(self, frame_idx: int, total: int) -> None:
        self.slider.blockSignals(True)
        self.slider.setRange(0, max(0, total - 1))
        self.slider.setValue(frame_idx)
        self.slider.blockSignals(False)

    def update_play_button(self, playing: bool) -> None:
        import qtawesome as qta
        from PySide6.QtCore import QSize
        self.btn_play.setText("")
        self.btn_play.setIcon(qta.icon("ph.pause-fill" if playing else "ph.play-fill", color=Palette().bg_root))
        self.btn_play.setIconSize(QSize(18, 18))
        texto = self._i18n.t("video.pause" if playing else "video.play")
        self.btn_play.setToolTip(texto + "   ·   " + self._i18n.t("video.tecla_k").replace("[", "(").replace("]", ")"))
        self.btn_play.setAccessibleName(texto)

    def update_marks_label(self, ann_start: Optional[int], ann_end: Optional[int]) -> None:
        self.set_hud_state(ann_start is not None and ann_end is None, self.zoom_bar._atleta, ann_start or 0)
        if self._modo_pro:
            if ann_start is None and ann_end is None:
                self.lbl_marks.setText("")
                return
            ini = f"f{ann_start}" if ann_start is not None else "—"
            fin = f"f{ann_end}" if ann_end is not None else "…"
            self.lbl_marks.setText(f"{ini} → {fin}")
            return
        s = str(ann_start) if ann_start is not None else "--"
        e = str(ann_end) if ann_end is not None else "--"
        self.lbl_marks.setText(f"M:{s}-{e}")

    def set_modo_fases(self, activo: bool) -> None:
        self._modo_fases = bool(activo)
        self.btn_mark_start.setVisible(not activo)
        self.btn_mark_end.setVisible(not activo and not getattr(self, "_modo_eventos", False))
        self._live_stats.setVisible(not activo)
        self.lbl_pass.setVisible(not activo)
        self.timeline.setFixedHeight(Palette().overview_height)

    def set_modo_eventos(self, activo: bool) -> None:
        self._modo_eventos = bool(activo)
        self.btn_mark_end.setVisible(not activo and not getattr(self, "_modo_fases", False))

    def set_pass_label(self, pass_num: int, athlete: str) -> None:
        if pass_num == 0 or not athlete:
            self.lbl_pass.setText("")
        else:
            self.lbl_pass.setText(
                self._i18n.t("pro.passe", n=str(pass_num)) if self._modo_pro else
                self._i18n.t("video.pass_label",
                             pass_num=str(pass_num), athlete=athlete))
            self.lbl_pass.setToolTip(self._i18n.t("pro.passe_tooltip", n=str(pass_num), atleta=athlete))

    def update_fight_label(self, fight_start: Optional[int], fight_end: Optional[int], fps: float) -> None:
        self.timeline.set_fight_markers(fight_start, fight_end)
        if fight_start is None or fight_end is None:
            if fight_start is None:
                self.lbl_fight.setText("F:--")
            else:
                self.lbl_fight.setText("" if self._modo_pro
                                       else f"F:{fight_start}-")
                self.btn_fight_start.setToolTip(
                    self._i18n.t("pro.inicio_combate", frame=str(fight_start)) + " (F)")
            return
        dur = abs(fight_end - fight_start) / fps if fps > 0 else 0.0
        self.lbl_fight.setText("" if self._modo_pro
                               else f"F:{fight_start}-{fight_end} {dur:.1f}s")
        self.lbl_fight.setToolTip(self._i18n.t("pro.combate_tooltip", inicio=str(fight_start),
                                               fim=str(fight_end), dur=f"{dur:.1f}"))
        self.btn_fight_start.setToolTip(self._i18n.t("pro.inicio_combate", frame=str(fight_start)) + " (F)")
        self.btn_fight_end.setToolTip(self._i18n.t("pro.fim_combate", frame=str(fight_end)) + " (G)")
        self.timeline.set_fight_markers(fight_start, fight_end)

    def set_round_label(self, current: int, total: int,
                        fase: str = "") -> None:
        if total > 0 and current > 0:
            texto = self._i18n.t("video.asalto", n=current, total=total)
            if fase:
                texto += f"   ·   {fase}"
            self._round_label.setToolTip(texto)
            p = Palette()
            puntos = " ".join(f"<span style='color:{p.text_primary if n == current else p.text_tertiary}'>●</span>"
                              for n in range(1, total + 1))
            self._round_label.setText(puntos + (f"  {fase}" if fase else ""))
        else:
            self._round_label.setText("")

    def set_corner_colors(self, color_a: str, color_b: str) -> None:
        self._color_a = Palette().aka
        self._color_b = Palette().ao

    def update_fight_timer(self, current_frame: int, fight_start: int, fps: float) -> None:
        if fight_start is None or fps <= 0:
            self._fight_timer.setText("00:00")
            return
        elapsed_s = max(0, (current_frame - fight_start) / fps)
        m = int(elapsed_s) // 60
        s = int(elapsed_s) % 60
        self._fight_timer.setText(f"{m:02d}:{s:02d}")

    def set_recording_indicator(self, active: bool) -> None:
        self._actualizar_borde()

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._ajustar_volumen()

    def _ajustar_volumen(self):
        if not hasattr(self, 'sld_volume') or getattr(self, '_ajustando_controles', False):
            return
        self._ajustando_controles = True
        try:
            from PySide6.QtWidgets import QSizePolicy
            candidatos = (self.lbl_pass, self.lbl_info)
            ancho = self._transporte.width()
            marcas = [getattr(self, nombre) for nombre in self._TECLAS]
            for control in marcas:
                clase(control, 'compacto', False)
                control.setMinimumWidth(control.sizeHint().width())
                control.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
            elementos = []
            for i in range(self._ctrl.count()):
                control = self._ctrl.itemAt(i).widget()
                if control is not None and control is not self.sld_volume:
                    if not control.isHidden() or control in candidatos:
                        if control is not self.lbl_pass or not getattr(self, '_modo_fases', False):
                            elementos.append(control)
            def requerido(controles):
                return sum(max(c.minimumWidth(), c.sizeHint().width()) for c in controles) + max(0, len(controles) - 1) * 8
            colapsar = requerido(elementos) + 80 > ancho
            for control in candidatos:
                visible = control in elementos and requerido(elementos) <= ancho
                if not visible and control in elementos:
                    elementos.remove(control)
                control.setVisible(visible)
            if requerido(elementos) > ancho:
                for control in marcas:
                    clase(control, 'compacto', True)
                    control.setMinimumWidth(control.sizeHint().width())
            self._fight_timer.setToolTip(self.lbl_info.text())
            if colapsar != self._volumen_flotante:
                self._volumen_flotante = colapsar
                self._ctrl.removeWidget(self.sld_volume)
                if colapsar:
                    self.sld_volume.setParent(self, Qt.ToolTip)
                    self.sld_volume.hide()
                else:
                    self.sld_volume.setParent(self._transporte)
                    self._ctrl.addWidget(self.sld_volume)
                    self.sld_volume.show()
        finally:
            self._ajustando_controles = False

    def _ocultar_volumen(self):
        if self._volumen_flotante and not self.btn_mute.underMouse() and not self.sld_volume.underMouse():
            self.sld_volume.hide()

    def _on_speed_change(self, idx: int) -> None:
        self.speed_changed.emit(self._video_config.speed_options[idx])

    def _on_volume_change(self, value: int) -> None:
        self.volume_changed.emit(value / 100.0)
        if not self._muted:
            self._icono_sonido(value == 0)

    def _on_mute_clicked(self) -> None:
        self._muted = not self._muted
        self._icono_sonido(self._muted)
        self.mute_toggled.emit(self._muted)

    def _outline_btn(self, text: str, color: str, callback) -> QPushButton:
        control = boton(text)
        control.clicked.connect(callback)
        return control

    def _mark_btn_compact(self, text: str, color: str, callback) -> QPushButton:
        return self._outline_btn(text, color, callback)

    def _flat_btn(self, text: str, fg: str, callback, font_size: int = 12) -> QPushButton:
        control = boton(text, 'fantasma')
        control.clicked.connect(callback)
        return control

    def wheelEvent(self, event) -> None:
        pixel = event.pixelDelta()
        angle = event.angleDelta()
        if not pixel.isNull():
            dy = pixel.y()
        elif not angle.isNull():
            dy = angle.y()
        else:
            return
        mods = event.modifiers()
        self.wheel_scrolled.emit(dy, bool(mods & Qt.ControlModifier), bool(mods & Qt.ShiftModifier))

    def _icono_sonido(self, silenciado: bool) -> None:
        import qtawesome as qta
        from PySide6.QtCore import QSize
        self.btn_mute.setIcon(qta.icon("ph.speaker-slash" if silenciado else "ph.speaker-high",
                                      color=Palette().text_secondary))
        self.btn_mute.setIconSize(QSize(16, 16))
