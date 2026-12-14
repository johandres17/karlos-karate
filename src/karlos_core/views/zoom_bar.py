from __future__ import annotations

from karlos_core.views.theme import Palette
from karlos_core.views.tinta_tiempo import TintaTiempo
from karlos_core.formato import COMPETIDORES

from typing import Optional

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from karlos_core.models.technique import AppColors

VENTANA_S = 2.0
ALTO = 78
ALTO_CARRIL = Palette().detail_lane_height
HUECO_CARRIL = Palette().space_4
CARRILES_MAX = 2
ALTO_FRANJA = CARRILES_MAX * ALTO_CARRIL + (CARRILES_MAX - 1) * HUECO_CARRIL
ANCHO_MIN_ETIQUETA = 44
UMBRAL_ARRASTRE = 3
FACTOR_RAPIDO = 5.0


class ZoomBar(QWidget):
    frame_pedido = Signal(int)

    def __init__(self, colors: AppColors, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._c = colors
        self._tinta = TintaTiempo()
        self._anotadas: list[tuple[int, int, str, bool]] = []
        self._eventos = None
        self._rotulos: dict[str, str] = {}
        self._pendiente = False
        self._margen = 0
        self._frame = 0
        self._total = 1
        self._fps = 30.0
        self._ini: Optional[int] = None
        self._fin: Optional[int] = None
        self._atleta = "AKA"
        self._raton_x: Optional[float] = None
        self._recorrido = 0.0
        self._resto = 0.0
        self.setFixedHeight(ALTO)
        self.setCursor(Qt.OpenHandCursor)

    def set_atleta(self, atleta: str) -> None:
        self._atleta = atleta
        self.update()

    def set_video(self, total: int, fps: float) -> None:
        self._total = max(1, total)
        self._fps = fps if fps > 0 else 30.0
        self.update()

    def set_frame(self, frame: int) -> None:
        if frame != self._frame:
            self._frame = frame
            self.update()

    def set_anotadas(self, tramos) -> None:
        self._anotadas = [(int(a), int(b), str(e), bool(p))
                          for a, b, e, p in tramos if int(b) >= int(a)]
        self.update()

    def set_eventos(self, records):
        self._eventos = list(records)
        self._rotulos = {}
        self.update()

    def _rotulo_de_fase(self, estado: str) -> str:
        if estado not in self._rotulos:
            from karlos_core.tiempo_movimiento import rotulo_de_fase
            self._rotulos[estado] = rotulo_de_fase(estado)
        return self._rotulos[estado]

    def set_marcas(self, inicio: Optional[int], fin: Optional[int]) -> None:
        self._ini, self._fin = inicio, fin
        self.update()

    def _rango(self) -> tuple[int, int]:
        media = int(VENTANA_S * self._fps)
        return self._frame - media, self._frame + media

    def _x(self, frame: int) -> float:
        a, b = self._rango()
        return self._margen + (frame - a) / max(1, b - a) * (self.width() - 2 * self._margen)

    def _frame_en(self, x: float) -> int:
        a, b = self._rango()
        f = a + ((x - self._margen) / max(1, self.width() - 2 * self._margen)) * (b - a)
        return max(0, min(self._total - 1, int(round(f))))

    def mousePressEvent(self, event) -> None:
        self._raton_x = event.position().x()
        self._recorrido = 0.0
        self._resto = 0.0
        self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, event) -> None:
        if self._raton_x is None:
            return
        x = event.position().x()
        dx = x - self._raton_x
        self._raton_x = x
        self._recorrido += abs(dx)
        self._desplazar(dx, event.modifiers() & Qt.ShiftModifier)

    def _desplazar(self, dx: float, rapido: bool) -> None:
        a, b = self._rango()
        por_pixel = (b - a) / max(1, self.width() - 2 * self._margen)
        avance = -dx * por_pixel * (FACTOR_RAPIDO if rapido else 1.0) + self._resto
        entero = int(avance)
        self._resto = avance - entero
        if entero:
            destino = max(0, min(self._total - 1, self._frame + entero))
            if destino != self._frame:
                self._frame = destino
                self.update()
                self.frame_pedido.emit(destino)

    def mouseReleaseEvent(self, event) -> None:
        if self._raton_x is not None and self._recorrido < UMBRAL_ARRASTRE:
            self.frame_pedido.emit(self._frame_en(event.position().x()))
        self._raton_x = None
        self._resto = 0.0
        self.setCursor(Qt.OpenHandCursor)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self._tinta
        w, h = self.width(), self.height()
        p.setClipRect(QRectF(self._margen, 0, w - 2 * self._margen, h))
        a, b = self._rango()
        t.regla(p, w, a, b, self._fps, self._x)
        arriba = self._base_franja()
        if self._eventos is not None:
            for record in self._eventos:
                f0, f1 = getattr(record, 'f_start', None), getattr(record, 'f_end', None)
                atleta = getattr(record, 'athlete', '')
                if f0 is None or f1 is None or f1 < a or f0 > b or atleta not in COMPETIDORES:
                    continue
                tecnica = getattr(record, 'technique', '')
                fase = getattr(record, 'category', '') == 'PHASE'
                parada = (getattr(record, 'category', '') in ('REFEREE STOP', 'REFEREE')
                          or tecnica == 'stoppage')
                clave = 'neutro' if parada else ('aka' if atleta == COMPETIDORES[0] else 'ao')
                if fase and not parada and tecnica != 'fighting':
                    clave += '_suave'
                y = arriba + (0 if atleta == COMPETIDORES[0] else ALTO_CARRIL + HUECO_CARRIL)
                caja = QRectF(self._x(f0), y, max(2, self._x(f1) - self._x(f0)), ALTO_CARRIL)
                seleccionado = self._ini == f0 and self._fin == f1 and atleta == self._atleta
                t.clip(p, caja, clave, self._rotulo_de_fase(tecnica) if fase else tecnica,
                       f0 == f1, seleccionado, self._margen, w - self._margen)
        else:
            dentro = sorted((v for v in self._anotadas if v[1] >= a and v[0] <= b), key=lambda v: v[0])
            clave = 'aka' if self._atleta == 'AKA' else 'ao'
            for (f0, f1, etiqueta, parada), carril in zip(dentro, self._carriles(dentro)):
                if carril < CARRILES_MAX:
                    caja = QRectF(self._x(f0), arriba + carril * (ALTO_CARRIL + HUECO_CARRIL),
                                  max(2, self._x(f1) - self._x(f0)), ALTO_CARRIL)
                    t.clip(p, caja, 'neutro' if parada else clave, etiqueta, f0 == f1,
                           izquierda=self._margen, derecha=w - self._margen)
        if self._ini is not None and (self._pendiente or self._fin is not None):
            fin = self._frame if self._fin is None else self._fin
            x0, x1 = sorted((self._x(self._ini), self._x(fin)))
            caja = QRectF(x0, arriba, max(2, x1 - x0), ALTO_FRANJA)
            p.setPen(t.seleccion if self._fin is not None else Qt.NoPen)
            p.setBrush(Qt.NoBrush if self._fin is not None else t.pinceles['pendiente'])
            p.drawRoundedRect(caja, 6, 6)
        for marca in (self._ini, self._fin):
            if marca is not None and a <= marca <= b:
                x = int(self._x(marca))
                p.setPen(t.seleccion)
                p.drawLine(x, arriba, x, arriba + ALTO_FRANJA)
        t.cursor(p, self._x(self._frame), h)
        p.end()

    def _base_franja(self) -> int:
        return self.height() - 16 - ALTO_FRANJA

    def _carriles(self, visibles) -> list[int]:
        fin_de_carril: list[int] = []
        salida = []
        for f0, f1, _e, _p in visibles:
            for i, fin in enumerate(fin_de_carril):
                if f0 > fin:
                    fin_de_carril[i] = f1
                    salida.append(i)
                    break
            else:
                fin_de_carril.append(f1)
                salida.append(len(fin_de_carril) - 1)
        return salida

