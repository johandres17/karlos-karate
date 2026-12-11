from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QObject, QTimer

ESPERA_MS = 180

INTERVALO_MS = 16

INTERVALO_SALTO_MS = 45


class PasoSostenido(QObject):
    def __init__(self, paso: Callable[[int], None], parent=None) -> None:
        super().__init__(parent)
        self._paso = paso
        self._delta = 0
        self._arranque = QTimer(self)
        self._arranque.setSingleShot(True)
        self._arranque.timeout.connect(self._empezar_barrido)
        self._barrido = QTimer(self)
        self._barrido.timeout.connect(self._repetir)

    def pulsar(self, delta: int) -> None:
        if delta == self._delta and (self._arranque.isActive()
                                     or self._barrido.isActive()):
            return
        self._delta = delta
        self._paso(delta)
        self._barrido.stop()
        self._arranque.start(ESPERA_MS)

    def soltar(self) -> None:
        self._arranque.stop()
        self._barrido.stop()
        self._delta = 0

    @property
    def barriendo(self) -> bool:
        return self._barrido.isActive()

    def _empezar_barrido(self) -> None:
        if self._delta:
            self._barrido.start(INTERVALO_MS if abs(self._delta) <= 1
                                else INTERVALO_SALTO_MS)

    def _repetir(self) -> None:
        if self._delta:
            self._paso(self._delta)
        else:
            self._barrido.stop()
