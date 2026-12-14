from __future__ import annotations

from karlos_core.views.componentes import apariencia

import os

from PySide6.QtCore import QEasingCurve, QEvent, QObject, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QGuiApplication, QPainter
from PySide6.QtWidgets import QApplication, QGraphicsOpacityEffect, QWidget

from karlos_core.views.theme import Palette
from karlos_core.views.componentes import color_qt

DURACION_MS = 120
SUBIDA_PX = 0


def duracion(ms: int) -> int:
    return 0 if (QGuiApplication.platformName() in ('offscreen', 'minimal')
                 or 'PYTEST_CURRENT_TEST' in os.environ) else ms


class _Aparicion(QObject):
    def __init__(self, widget):
        super().__init__(widget)
        self._hecho = False
        self._animacion = QVariantAnimation(self)
        self._animacion.setEasingCurve(QEasingCurve.OutCubic)
        widget.installEventFilter(self)

    def eventFilter(self, objeto, evento):
        if evento.type() == QEvent.Show and not self._hecho:
            self._hecho = True
            if duracion(DURACION_MS):
                if objeto.isWindow():
                    self._animacion.valueChanged.connect(objeto.setWindowOpacity)
                else:
                    efecto = QGraphicsOpacityEffect(objeto)
                    objeto.setGraphicsEffect(efecto)
                    self._animacion.valueChanged.connect(efecto.setOpacity)
                    self._animacion.finished.connect(lambda: objeto.setGraphicsEffect(None))
                self._animacion.setDuration(duracion(DURACION_MS))
                self._animacion.setStartValue(0.0)
                self._animacion.setEndValue(1.0)
                self._animacion.start()
        return False


def aparecer(widget) -> None:
    widget._aparicion = _Aparicion(widget)


class _Tinte(QWidget):
    def __init__(self, widget, tecla=''):
        super().__init__(widget)
        self._widget = widget
        self._tecla = tecla
        self._color = color_qt(Palette().zoom_window)
        self._intensidad = 0.0
        self._animacion = QVariantAnimation(self)
        self._animacion.setEasingCurve(QEasingCurve.OutCubic)
        self._animacion.valueChanged.connect(self._cambiar)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        apariencia(self, 'animaciones_1')
        self.setGeometry(widget.rect())
        widget.installEventFilter(self)
        if tecla:
            QApplication.instance().installEventFilter(self)
        if hasattr(widget, 'pressed'):
            widget.pressed.connect(self.destellar)
        self.show()

    def _cambiar(self, valor):
        self._intensidad = float(valor)
        self.update()

    def _animar(self, inicio, fin, ms):
        self._animacion.stop()
        if not duracion(ms):
            self._cambiar(fin)
            return
        self._animacion.setDuration(duracion(ms))
        self._animacion.setStartValue(inicio)
        self._animacion.setEndValue(fin)
        self._animacion.start()

    def destellar(self):
        self._color = color_qt(Palette().marking_flash)
        self.raise_()
        self._animar(1.0, 0.0, 140)

    def eventFilter(self, objeto, evento):
        tipo = evento.type()
        if objeto is self._widget:
            if tipo == QEvent.Resize:
                self.setGeometry(self._widget.rect())
            elif tipo in (QEvent.Enter, QEvent.Leave):
                self._color = color_qt(Palette().zoom_window)
                self.raise_()
                self._animar(self._intensidad, 1.0 if tipo == QEvent.Enter else 0.0, 90)
        elif self._tecla and tipo == QEvent.Shortcut and self._widget.isVisible():
            if evento.key().toString().upper() == self._tecla:
                self.destellar()
        return False

    def paintEvent(self, evento):
        if self._intensidad <= 0:
            return
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        pintor.setOpacity(self._intensidad)
        pintor.setPen(Qt.NoPen)
        pintor.setBrush(self._color)
        pintor.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1),
                               Palette().radius_control, Palette().radius_control)


def animar_control(widget, tecla=''):
    if not duracion(90):
        return
    widget._tinte = _Tinte(widget, tecla)


class SelectorDeslizante(QObject):
    def __init__(self, contenedor, botones):
        super().__init__(contenedor)
        self._botones = botones
        self._indicador = QWidget(contenedor)
        self._indicador.setAttribute(Qt.WA_TransparentForMouseEvents)
        apariencia(self._indicador, 'animaciones_2')
        self._animacion = QVariantAnimation(self)
        self._animacion.setEasingCurve(QEasingCurve.OutCubic)
        self._animacion.valueChanged.connect(self._indicador.setGeometry)
        contenedor.installEventFilter(self)

    def elegir(self, indice):
        if indice < 0:
            self._indicador.hide()
            return
        destino = self._botones[indice].geometry()
        self._indice = indice
        self._animacion.stop()
        if not duracion(130):
            self._indicador.setGeometry(destino)
            return
        self._animacion.setDuration(duracion(130))
        self._animacion.setStartValue(self._indicador.geometry())
        self._animacion.setEndValue(destino)
        self._indicador.show()
        self._indicador.raise_()
        self._animacion.start()

    def eventFilter(self, objeto, evento):
        if evento.type() in (QEvent.Resize, QEvent.Show):
            self._indicador.setGeometry(self._botones[getattr(self, '_indice', 0)].geometry())
        return False
