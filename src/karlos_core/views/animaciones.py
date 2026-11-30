from __future__ import annotations

from PySide6.QtCore import (QAbstractAnimation, QEasingCurve, QEvent,
                            QObject, QPoint, QPropertyAnimation)

DURACION_MS = 190
SUBIDA_PX = 12


class _Aparicion(QObject):
    def __init__(self, widget):
        super().__init__(widget)
        self._hecho = False
        widget.installEventFilter(self)

    def eventFilter(self, objeto, evento):
        if evento.type() == QEvent.Type.Show and not self._hecho:
            self._hecho = True
            self._animar(objeto)
        return False

    def _animar(self, w) -> None:
        fundido = QPropertyAnimation(w, b"windowOpacity", self)
        fundido.setDuration(DURACION_MS)
        fundido.setStartValue(0.0)
        fundido.setEndValue(1.0)
        fundido.setEasingCurve(QEasingCurve.Type.OutCubic)

        destino = w.pos()
        subida = QPropertyAnimation(w, b"pos", self)
        subida.setDuration(DURACION_MS)
        subida.setStartValue(destino + QPoint(0, SUBIDA_PX))
        subida.setEndValue(destino)
        subida.setEasingCurve(QEasingCurve.Type.OutCubic)

        fundido.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)
        subida.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)


def aparecer(widget) -> None:
    from PySide6.QtGui import QGuiApplication
    if QGuiApplication.platformName() in ("offscreen", "minimal"):
        return
    widget.setWindowOpacity(0.0)
    _Aparicion(widget)
