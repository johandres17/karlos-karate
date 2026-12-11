from __future__ import annotations

from karlos_core.views.theme import Palette

from typing import Optional

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import QSizePolicy, QWidget

from karlos_core import catalogo


class ContadorFaltas(QWidget):
    LADO = 6
    HUECO = 4
    SEPARACION = 4

    def __init__(self, colors, parent: Optional[QWidget] = None,
                 deporte=None) -> None:
        super().__init__(parent)
        deporte = deporte or catalogo.activo()
        self._c = colors
        self._escalera = deporte.reglamento.escalera_de_faltas
        self._competidores = deporte.competidores
        self.peldaños = len(self._escalera)
        self._aka = 0
        self._ao = 0
        ancho = (self.peldaños + 1) * (self.LADO + self.HUECO) - self.HUECO
        alto = 28
        self.setFixedSize(ancho, alto)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self._refrescar_tooltip()

    def set_faltas(self, aka: int, ao: int) -> None:
        aka, ao = max(0, int(aka)), max(0, int(ao))
        if (aka, ao) == (self._aka, self._ao):
            return
        self._aka, self._ao = aka, ao
        self._refrescar_tooltip()
        self.update()

    def _refrescar_tooltip(self) -> None:
        def texto(n: int) -> str:
            return "sem faltas" if n <= 0 else self._escalera[min(n, self.peldaños) - 1]
        a, b = self._competidores
        self.setToolTip(f"{a.etiqueta}: {texto(self._aka)}   ·   {b.etiqueta}: {texto(self._ao)}")

    def _color(self, indice: int, encendido: bool, competidor) -> QColor:
        if not encendido:
            return QColor(Palette().surface_3)
        return QColor(getattr(self._c, competidor.color))

    def paintEvent(self, evento) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cuentas = (self._aka, self._ao)
        for fila, (competidor, n) in enumerate(zip(self._competidores, cuentas)):
            y = 6 + fila * (self.LADO + self.SEPARACION)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(getattr(self._c, competidor.color)))
            p.drawEllipse(QRectF(0, y, self.LADO, self.LADO))
            for i in range(self.peldaños):
                col = (self.peldaños - 1 - i) if fila == 0 else i
                x = (col + 1) * (self.LADO + self.HUECO)
                p.setBrush(self._color(i, i < n, competidor))
                p.drawEllipse(QRectF(x, y, self.LADO, self.LADO))
        p.end()
