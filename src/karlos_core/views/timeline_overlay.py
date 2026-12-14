from __future__ import annotations

from karlos_core.views.componentes import apariencia

from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt, Signal, QVariantAnimation, QEasingCurve
from PySide6.QtGui import QBrush, QColor, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QToolTip, QWidget

from karlos_core.views.theme import Palette, Typography
from karlos_core.views.tinta_tiempo import TintaTiempo

_p = Palette()

_FIGHT_START_COLOR = QColor(_p.success_alt)
_FIGHT_END_COLOR = QColor(_p.aka_dark)


_ASALTO_COLOR = QColor(_p.text_primary)
_ASALTO_TEXTO = QColor(_p.text_primary)
_FASE_BANDA = {"fighting": QColor(_p.border_hover), "stoppage": QColor(_p.border_hover)}
_FASE_FUERTE = {"fighting": QColor(_p.border_hover), "non_fighting": QColor(_p.border_hover),
                "stoppage": QColor(_p.border_hover)}
_FALTA_COLOR = QColor(_p.border_hover)
_FALTA_BORDE = QColor(_p.text_primary)
_CURSOR_COLOR = QColor(_p.text_primary)
_CURSOR_SOMBRA = QColor(_p.border_hover)


class TimelineOverlay(QWidget):
    seek_requested = Signal(int)

    _color_a = QColor(_p.timeline_aka)
    _color_b = QColor(_p.ao_dark)
    AKA_COLOR = property(lambda self: self._color_a)
    AO_COLOR = property(lambda self: self._color_b)
    PADDING_H = 4

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._tinta = TintaTiempo()
        self._fps = 30.0
        self._records: list = []
        self._total_frames: int = 1
        self._fight_start: Optional[int] = None
        self._fight_end: Optional[int] = None
        self._solo_atleta: Optional[str] = None
        self._posicion: int = 0
        self._arrastrando: bool = False
        self.setMouseTracking(True)
        self.setFixedHeight(Palette().overview_height)
        self._radio = float(Palette().playhead_radius)
        self._hover = False
        self._animacion = QVariantAnimation(self)
        self._animacion.setEasingCurve(QEasingCurve.OutCubic)
        self._animacion.valueChanged.connect(self._cambiar_radio)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)


    def set_corner_colors(self, color_a: str, color_b: str) -> None:
        self._color_a = QColor(Palette().aka)
        self._color_b = QColor(Palette().ao)
        self.update()
        if hasattr(self, "regla"):
            self.regla.actualizar()

    def set_data(self, records: list, total_frames: int) -> None:
        self._records = list(records) if records else []
        self._total_frames = max(total_frames, 1)
        self.update()
        if hasattr(self, "regla"):
            self.regla.actualizar()

    def set_position(self, frame: int) -> None:
        if frame != self._posicion:
            self._posicion = frame
            self.update()
        if hasattr(self, "regla"):
            self.regla.actualizar()

    def set_asaltos(self, asaltos: list) -> None:
        self._asaltos = list(asaltos or [])
        self.update()
        if hasattr(self, "regla"):
            self.regla.actualizar()

    def set_fases(self, fases: list, fuerte: bool = False) -> None:
        self._fases = list(fases or [])
        self._fases_fuertes = bool(fuerte)
        self.update()
        if hasattr(self, "regla"):
            self.regla.actualizar()

    def set_solo_atleta(self, atleta: Optional[str]) -> None:
        self._solo_atleta = atleta
        self.update()
        if hasattr(self, "regla"):
            self.regla.actualizar()

    def set_fight_markers(self, fight_start: Optional[int], fight_end: Optional[int]) -> None:
        self._fight_start = fight_start
        self._fight_end = fight_end
        self.update()
        if hasattr(self, "regla"):
            self.regla.actualizar()


    def _x(self, frame):
        return self.PADDING_H + frame / self._total_frames * (self.width() - self.PADDING_H * 2)

    def _cambiar_radio(self, valor):
        self._radio = float(valor)
        self.update()

    def _animar_cursor(self, activo):
        from karlos_core.views.animaciones import duracion
        self._animacion.stop()
        destino = float(Palette().playhead_hover_radius if activo else Palette().playhead_radius)
        if not duracion(120):
            self._cambiar_radio(destino)
            return
        self._animacion.setDuration(duracion(120))
        self._animacion.setStartValue(self._radio)
        self._animacion.setEndValue(destino)
        self._animacion.start()

    def enterEvent(self, evento):
        self._hover = True
        self._animar_cursor(True)
        super().enterEvent(evento)

    def leaveEvent(self, evento):
        self._hover = False
        self._animar_cursor(self._arrastrando)
        super().leaveEvent(evento)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        t = self._tinta
        w, h = self.width(), self.height()
        centro = h / 2
        izquierda, derecha = self._x(0), self._x(self._total_frames)
        painter.setPen(Qt.NoPen)
        painter.setBrush(t.pinceles['pista'])
        painter.drawRoundedRect(QRectF(izquierda, centro - 2, derecha - izquierda, 4), 2, 2)
        painter.setBrush(t.pinceles['texto'])
        painter.drawRoundedRect(QRectF(izquierda, centro - 2, max(0, self._x(self._posicion) - izquierda), 4), 2, 2)
        for ini, fin, estado in getattr(self, '_fases', []):
            if estado == 'stoppage':
                painter.setBrush(t.pinceles['parada'])
                painter.drawRoundedRect(QRectF(self._x(ini), centro - 2, max(2, self._x(fin + 1) - self._x(ini)), 4), 2, 2)
        for record in self._records:
            ini, fin = getattr(record, 'f_start', None), getattr(record, 'f_end', None)
            atleta = getattr(record, 'athlete', '')
            if ini is None or fin is None or atleta not in ('AKA', 'AO'):
                continue
            if self._solo_atleta is not None and atleta != self._solo_atleta:
                continue
            clave = 'aka' if atleta == 'AKA' else 'ao'
            y = centro - Palette().space_12 if atleta == 'AKA' else centro + Palette().medida_6
            alto = Palette().overview_lane_height
            if (getattr(record, 'category', '') in ('REFEREE STOP', 'REFEREE')
                    or getattr(record, 'technique', '') == 'stoppage'):
                clave, y, alto = 'parada', centro - 2, 4
            painter.setBrush(t.pinceles[clave])
            if fin <= ini:
                painter.drawEllipse(QPointF(self._x(ini), y + alto / 2), 3, 3)
            else:
                painter.drawRoundedRect(QRectF(self._x(ini), y, max(2, self._x(fin) - self._x(ini)), alto), alto / 2, alto / 2)
        for frame in (self._fight_start, self._fight_end):
            if frame is not None:
                painter.setPen(t.plumas['texto'])
                x = self._x(frame)
                painter.drawLine(QPointF(x, centro - 5), QPointF(x, centro + 5))
        for n, ini, fin in getattr(self, '_asaltos', []):
            painter.setFont(t.fuente)
            for frame in (ini, fin):
                if frame is None:
                    continue
                painter.setPen(t.discontinua)
                x = self._x(frame)
                painter.drawLine(QPointF(x, centro - 5), QPointF(x, centro + 5))
            painter.setPen(t.plumas['texto'])
            painter.drawText(QRectF(self._x(ini) + 3, 0, 28, 12), Qt.AlignLeft, f'R{n}')
        if getattr(self, '_zoom_visible', False):
            x0 = max(self.PADDING_H, self._x(self._posicion - 2 * self._fps))
            x1 = min(w - self.PADDING_H, self._x(self._posicion + 2 * self._fps))
            painter.setBrush(t.pinceles['ventana'])
            painter.setPen(t.plumas['texto'])
            painter.drawRoundedRect(QRectF(x0, 1, max(2, x1 - x0), h - 2), 6, 6)
        t.cursor(painter, self._x(self._posicion), h)
        painter.setPen(Qt.NoPen)
        painter.setBrush(t.pinceles['principal'])
        painter.drawEllipse(QPointF(self._x(self._posicion), centro), self._radio, self._radio)
        painter.end()
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._arrastrando:
            self.seek_requested.emit(self._frame_at_x(event.position().x()))
            return
        if not self._records:
            QToolTip.hideText()
            return

        x = event.position().x()
        y = event.position().y()
        frame = self._frame_at_x(x)
        athlete = self._athlete_at_y(y)
        record = self._record_at_frame_and_track(frame, athlete)
        if record:
            tooltip = (
                f"{record.technique} [{record.athlete}]\n"
                f"Score: {record.score} | "
                f"Frames: {record.f_start}–{record.f_end} | "
                f"Duration: {record.duration_s:.1f}s"
            )
            QToolTip.showText(event.globalPos(), tooltip, self)
        else:
            QToolTip.hideText()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        x = event.position().x()
        frame = self._frame_at_x(x)
        self._arrastrando = True
        self._animar_cursor(True)
        if self._records:
            record = self._record_at_frame_and_track(
                frame, self._athlete_at_y(event.position().y()))
            if record:
                self.seek_requested.emit(record.f_start)
                return
        self.seek_requested.emit(frame)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._arrastrando = False
        self._animar_cursor(self._hover)


    def _frame_at_x(self, x: int) -> int:
        usable_width = self.width() - self.PADDING_H * 2
        if usable_width <= 0:
            return 0
        ratio = max(0.0, min(1.0, (x - self.PADDING_H) / usable_width))
        return int(ratio * self._total_frames)

    def _athlete_at_y(self, y: float) -> str:
        return "AKA" if y < self.height() / 2 else "AO"

    def _record_at_frame_and_track(self, frame: int, athlete: str):
        for record in self._records:
            if record.athlete != athlete:
                continue
            if record.f_start <= frame <= record.f_end:
                return record
        return None


class ReglaTimeline(QWidget):
    def __init__(self, timeline):
        super().__init__()
        self._timeline = timeline
        self.setFixedHeight(18)
        fila = QHBoxLayout(self)
        fila.setContentsMargins(timeline.PADDING_H, 0, timeline.PADDING_H, 0)
        self.transcurrido = QLabel("0:00")
        self.total = QLabel("0:00")
        for etiqueta in (self.transcurrido, self.total):
            etiqueta.setFont(Typography.numerica())
            apariencia(etiqueta, 'timeline_overlay_98')
            etiqueta.setAttribute(Qt.WA_TransparentForMouseEvents)
        fila.addWidget(self.transcurrido)
        fila.addStretch()
        fila.addWidget(self.total)
        self.actualizar()

    def actualizar(self):
        t = self._timeline
        for etiqueta, frame in ((self.transcurrido, t._posicion), (self.total, t._total_frames)):
            segundos = max(0, int(frame / max(1, t._fps)))
            etiqueta.setText(f"{segundos // 60}:{segundos % 60:02d}")
        self.update()

    def mousePressEvent(self, event):
        self._timeline.mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._timeline._arrastrando:
            self._timeline.mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._timeline.mouseReleaseEvent(event)
