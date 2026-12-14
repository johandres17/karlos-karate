from __future__ import annotations

from karlos_core.views.theme import Palette

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QVBoxLayout, QWidget

from karlos_core import catalogo, identidad
from karlos_core.models.technique import AppColors
from karlos_core.utils.i18n import I18n
from karlos_core.views import inicio_comun as ic
from karlos_core.views.animaciones import aparecer

ANALISIS = "inicio/analisis"
TECNICO_TACTICO = "technical_tactical"
TIEMPO_MOVIMIENTO = "time_motion"
COMPLETO = "complete"
ANALISIS_POSIBLES = (TECNICO_TACTICO, TIEMPO_MOVIMIENTO, COMPLETO)
VOLVER_AL_DEPORTE = "sport"
CODIGO_VOLVER = 2


def analisis_por_defecto() -> str:
    valor = identidad.ajustes().value(ANALISIS, "")
    return valor if valor in ANALISIS_POSIBLES else _de_fabrica()


def _de_fabrica() -> str:
    ajustes = catalogo.activo().tiempo_movimiento() or {}
    valor = ajustes.get("default_analysis", COMPLETO)
    return valor if valor in ANALISIS_POSIBLES else COMPLETO


class DialogoAnalisis(QDialog):
    def __init__(self, colors: AppColors, parent: Optional[QWidget] = None,
                 con_deporte: bool = False) -> None:
        super().__init__(parent)
        self._con_deporte = con_deporte
        aparecer(self)
        self._c = colors
        self._i18n = I18n()
        self.analisis = analisis_por_defecto()
        self.setWindowTitle(identidad.en_marcha().nombre)
        self.setModal(True)
        self.setFixedSize(*ic.tamano())
        self.setStyleSheet(f"QDialog{{background:{colors.background};}}")
        self._build()
        from karlos_core.views.componentes import ordenar_tab
        ordenar_tab(self)
        self._traducir()
        self._marcar(self.analisis)

    def exec(self):
        marco = getattr(self, "_marco", None)
        return marco.ejecutar(self) if marco is not None else super().exec()

    def _build(self) -> None:
        c = self._c
        root = QVBoxLayout(self)
        root.setContentsMargins(Palette().space_32, Palette().space_24, Palette().space_32, Palette().space_24)
        root.setSpacing(Palette().medida_0)

        cab = ic.Cabecera(c, self._i18n)
        self._nombre = cab.nombre
        self._linea_deporte = cab.linea
        self._idioma = cab.idioma
        self._idioma.currentIndexChanged.connect(self._cambiar_idioma)
        root.addLayout(cab.layout)
        root.addStretch(1)

        self._pregunta = ic.etiqueta("", c.text, 22, 600)
        root.addWidget(self._pregunta)
        root.addSpacing(24)

        fila = QHBoxLayout()
        fila.setSpacing(Palette().space_16)
        self._tarjetas: dict[str, ic.Tarjeta] = {}
        for tecla, codigo in (("1", TIEMPO_MOVIMIENTO), ("2", TECNICO_TACTICO),
                              ("3", COMPLETO)):
            tarjeta = ic.Tarjeta(tecla, c)
            tarjeta.clicked = (lambda cod=codigo: self._elegir(cod))
            fila.addWidget(tarjeta, 1)
            self._tarjetas[codigo] = tarjeta
        root.addLayout(fila)
        root.addStretch(1)

        pie = QHBoxLayout()
        pie.setSpacing(8)
        self._otro_deporte = ic.boton_fantasma("", c)
        self._otro_deporte.clicked.connect(self._volver_al_deporte)
        self._otro_deporte.setVisible(self._con_deporte)
        pie.addWidget(self._otro_deporte)
        self._deporte = ic.etiqueta("", c.muted, 12)
        pie.addWidget(self._deporte)

        pie.addStretch(1)
        self._volver = ic.boton_fantasma("", c)
        self._volver.clicked.connect(self.reject)
        pie.addWidget(self._volver)
        self._entrar = ic.boton_primario("", c)
        self._entrar.clicked.connect(lambda: self._elegir(self.analisis))
        pie.addWidget(self._entrar)
        root.addLayout(pie)

    def _traducir(self) -> None:
        t = self._i18n.t
        self._linea_deporte.setText(ic.linea_de_marca(self._i18n))
        nombre = catalogo.activo().nombre
        descripcion = t("deporte.descripcion", deporte=nombre)
        self._deporte.setText(nombre if descripcion == nombre else f"{nombre}  ·  {descripcion}")
        self._otro_deporte.setText(t("inicio.otro_deporte"))
        self._pregunta.setText(t("analisis.pregunta"))
        for codigo, clave in ((TIEMPO_MOVIMIENTO, "tm"), (TECNICO_TACTICO, "tt"),
                              (COMPLETO, "completo")):
            self._tarjetas[codigo].poner_textos(t(f"analisis.{clave}"),
                                                t(f"analisis.{clave}_sub"))
        self._volver.setText(t("analisis.voltar" if self.parent() is not None
                               else "analisis.salir"))
        self._entrar.setText(t("analisis.entrar"))

    def _cambiar_idioma(self) -> None:
        codigo = self._idioma.currentData()
        if codigo and codigo != self._i18n.lang:
            self._i18n.set_lang(codigo)
            self._traducir()

    def _marcar(self, codigo: str) -> None:
        self.analisis = codigo
        for cod, tarjeta in self._tarjetas.items():
            tarjeta.marcar(cod == codigo)

    def _elegir(self, codigo: str) -> None:
        self._marcar(codigo)
        identidad.ajustes().setValue(ANALISIS, codigo)
        self.accept()

    def _volver_al_deporte(self) -> None:
        self.done(CODIGO_VOLVER)

    def keyPressEvent(self, evento) -> None:
        tecla = evento.key()
        if tecla == Qt.Key_Backspace and self._con_deporte:
            self._volver_al_deporte()
            return
        teclas = {Qt.Key_1: TIEMPO_MOVIMIENTO, Qt.Key_2: TECNICO_TACTICO, Qt.Key_3: COMPLETO}
        orden = (TIEMPO_MOVIMIENTO, TECNICO_TACTICO, COMPLETO)
        if tecla in teclas:
            self._elegir(teclas[tecla])
        elif tecla in (Qt.Key_Left, Qt.Key_Right):
            i = orden.index(self.analisis)
            i = max(0, i - 1) if tecla == Qt.Key_Left else min(len(orden) - 1, i + 1)
            self._marcar(orden[i])
        else:
            super().keyPressEvent(evento)


def elegir_al_inicio(colors: AppColors, parent: Optional[QWidget] = None,
                     actual: Optional[str] = None, con_deporte: bool = False, marco=None) -> Optional[str]:
    if not catalogo.activo().tiempo_movimiento():
        return COMPLETO
    pregunta = DialogoAnalisis(colors, parent, con_deporte)
    if actual in ANALISIS_POSIBLES:
        pregunta._marcar(actual)
    pregunta._marco = marco
    resultado = pregunta.exec()
    if resultado == CODIGO_VOLVER:
        return VOLVER_AL_DEPORTE
    if resultado != QDialog.DialogCode.Accepted:
        return None
    return pregunta.analisis
