from __future__ import annotations

from karlos_core.views.componentes import apariencia

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QGridLayout, QLabel, QPushButton, QVBoxLayout,
                               QWidget)

from karlos_core.models.technique import AppColors
from karlos_core.views.theme import Palette
from karlos_core.views.componentes import opcion


class GuidedPanel(QWidget):
    opcion_elegida = Signal(str)
    visibilidad_cambio = Signal(bool)

    def __init__(self, colors: AppColors, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._colors = colors
        self._claves: list[str] = []
        self._piezas: list[tuple[str, QWidget]] = []
        self._columnas = 0
        self._build()

    def _build(self) -> None:
        c = self._colors
        p = Palette.from_config(c)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(8)

        self._progreso = QLabel("")
        apariencia(self._progreso, 'guided_panel_37')
        lay.addWidget(self._progreso)

        self._rastro = QLabel("")
        self._rastro.setWordWrap(True)
        apariencia(self._rastro, 'guided_panel_38')
        lay.addWidget(self._rastro)

        self._pregunta = QLabel("")
        self._pregunta.setWordWrap(True)
        apariencia(self._pregunta, 'guided_panel_39')
        lay.addWidget(self._pregunta)

        self._opciones = QGridLayout()
        self._opciones.setHorizontalSpacing(Palette().space_8)
        self._opciones.setVerticalSpacing(Palette().space_4)
        self._opciones.setColumnStretch(0, 1)
        self._opciones.setColumnStretch(1, 1)
        lay.addLayout(self._opciones)

        self._aviso = QLabel("")
        self._aviso.setWordWrap(True)
        apariencia(self._aviso, 'guided_panel_40')
        self._aviso.setVisible(False)
        lay.addWidget(self._aviso)
        lay.addStretch(1)

        apariencia(self, 'guided_panel_42')
        self.setMinimumWidth(Palette().medida_230)
        self.setMinimumHeight(Palette().medida_240)
        self.setVisible(False)

    def mostrar_paso(self, pregunta: str, opciones: list[tuple[str, str]],
                     paso: int, total: int, cabecera: str,
                     respuestas: Optional[list[str]] = None,
                     grupos: tuple = ()) -> None:
        c = self._colors
        from karlos_core.utils.i18n import I18n
        self._progreso.setText(I18n().t("guia.paso", n=paso, total=total))
        self._progreso.setVisible(total > 1)
        self._rastro.setText("  ›  ".join(respuestas or []))
        self._rastro.setVisible(bool(respuestas))
        self._pregunta.setText(pregunta)
        self._aviso.setVisible(False)
        self._limpiar_opciones()
        self._claves = [clave for _, clave in opciones]
        titulos = dict(grupos or ())
        from karlos_core.views.animaciones import animar_control
        for i, (etiqueta, clave) in enumerate(opciones, start=1):
            if (i - 1) in titulos:
                cab = QLabel(titulos[i - 1])
                apariencia(cab, 'guided_panel_43')
                self._piezas.append(("grupo", cab))
            fila = opcion(etiqueta, str(i if i < 10 else 0))
            fila.setToolTip(etiqueta + f" ({i if i < 10 else 0})")
            animar_control(fila)
            fila.clicked.connect(lambda _=False, k=clave: self.opcion_elegida.emit(k))
            self._piezas.append(("opcion", fila))
        self._colocar(self._columnas_que_caben())
        self.setVisible(True)

    def _columnas_que_caben(self) -> int:
        filas = [w for tipo, w in self._piezas if tipo == "opcion"]
        if len(filas) < 4:
            return 1
        margenes = self.layout().contentsMargins()
        ancho = max(self.width(), self.minimumWidth()) - margenes.left() - margenes.right()
        columna = (ancho - self._opciones.horizontalSpacing()) // 2
        necesario = max(w.fontMetrics().horizontalAdvance(w.text()) for w in filas) + 56
        return 2 if necesario <= columna else 1

    def _colocar(self, columnas: int) -> None:
        self._columnas = columnas
        while self._opciones.count():
            self._opciones.takeAt(0)
        fila = columna = 0
        for tipo, w in self._piezas:
            if tipo == "grupo" or columnas == 1:
                if columna:
                    fila, columna = fila + 1, 0
                self._opciones.addWidget(w, fila, 0, 1, 2)
                fila += 1
                continue
            self._opciones.addWidget(w, fila, columna)
            columna += 1
            if columna == columnas:
                fila, columna = fila + 1, 0

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        if self._piezas and self._columnas_que_caben() != self._columnas:
            self._colocar(self._columnas_que_caben())

    def mostrar_espera(self, cabecera: str, respuestas: list[str], texto: str,
                       aviso: str = "") -> None:
        self._progreso.setText(cabecera)
        self._progreso.setVisible(bool(cabecera))
        self._rastro.setText("  ›  ".join(respuestas or []))
        self._rastro.setVisible(bool(respuestas))
        self._pregunta.setText(texto)
        self._limpiar_opciones()
        self._claves = []
        self._aviso.setText(aviso)
        self._aviso.setVisible(bool(aviso))
        self.setVisible(True)

    def _limpiar_opciones(self) -> None:
        while self._opciones.count():
            self._opciones.takeAt(0)
        for _tipo, w in self._piezas:
            w.hide()
            w.setParent(None)
            w.deleteLater()
        self._piezas = []
        self._columnas = 0

    def clave_de(self, numero: int) -> Optional[str]:
        if numero == 0:
            return self._claves[9] if len(self._claves) >= 10 else None
        if 1 <= numero <= min(9, len(self._claves)):
            return self._claves[numero - 1]
        return None

    def showEvent(self, evento):
        super().showEvent(evento)
        self.visibilidad_cambio.emit(True)

    def hideEvent(self, evento):
        super().hideEvent(evento)
        self.visibilidad_cambio.emit(False)

    def ocultar(self) -> None:
        self.setVisible(False)
