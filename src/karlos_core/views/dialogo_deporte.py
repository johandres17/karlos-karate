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

ULTIMO_DEPORTE = "inicio/ultimo_deporte"


def deporte_preseleccionado() -> Optional[str]:
    deportes = catalogo.registrados()
    if not deportes:
        return None
    ultimo = identidad.ajustes().value(ULTIMO_DEPORTE, "")
    return ultimo if ultimo in deportes else deportes[0]


def studio() -> object:
    return getattr(identidad.en_marcha(), "studio", None)


def deportes_de_fabrica() -> tuple[str, ...]:
    propio = getattr(studio(), "id", None)
    return tuple(d for d in catalogo.registrados() if d != propio)


def descripcion_de(deporte: str, i18n: I18n) -> str:
    paquete = catalogo.paquete(deporte)
    entrada = paquete.textos().get("deporte.descripcion") or I18n._STRINGS["deporte.descripcion"]
    texto = entrada.get(i18n.lang) or entrada.get("en") or ""
    return texto.format(deporte=paquete.nombre)


def _colores(deporte: str) -> AppColors:
    from karlos_core.utils.config_loader import load_config
    config, _meta = load_config(deporte)
    return config.colors


class DialogoDeporte(QDialog):
    def __init__(self, colors: AppColors, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        aparecer(self)
        self._c = colors
        self._i18n = I18n()
        self._deportes = deportes_de_fabrica()
        self._studio = studio()
        self.deporte = deporte_preseleccionado()
        if self._studio is not None and identidad.ajustes().value(ULTIMO_DEPORTE, "") == self._studio.id:
            self.deporte = self._studio.id
        self.setWindowTitle(identidad.en_marcha().nombre)
        self.setModal(True)
        self.setFixedSize(*ic.tamano())
        self.setStyleSheet(f"QDialog{{background:{colors.background};}}")
        self._build()
        from karlos_core.views.componentes import ordenar_tab
        ordenar_tab(self)
        self._traducir()
        self._marcar(self.deporte)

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
        self._linea = cab.linea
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
        for n, deporte in enumerate(self._deportes, 1):
            tarjeta = ic.Tarjeta(str(n), c)
            tarjeta.clicked = (lambda d=deporte: self._elegir(d))
            fila.addWidget(tarjeta, 1)
            self._tarjetas[deporte] = tarjeta
        self._tarjeta_studio = None
        if self._studio is not None:
            self._tarjeta_studio = ic.Tarjeta(str(len(self._deportes) + 1), c)
            self._tarjeta_studio.clicked = (lambda: self._elegir(self._studio.id))
            fila.addWidget(self._tarjeta_studio, 1)
        for tarjeta in self._todas_las_tarjetas():
            tarjeta.setFixedHeight(112)
        root.addLayout(fila)
        root.addStretch(1)

        pie = QHBoxLayout()
        pie.setSpacing(8)

        pie.addStretch(1)
        self._salir = ic.boton_fantasma("", c)
        self._salir.clicked.connect(self.reject)
        pie.addWidget(self._salir)
        self._entrar = ic.boton_primario("", c)
        self._entrar.clicked.connect(lambda: self._elegir(self.deporte))
        pie.addWidget(self._entrar)
        root.addLayout(pie)

    def _traducir(self) -> None:
        t = self._i18n.t
        self._linea.setText(ic.linea_de_marca(self._i18n))
        self._pregunta.setText(t("inicio.que_deporte"))
        for deporte, tarjeta in self._tarjetas.items():
            tarjeta.poner_textos(catalogo.paquete(deporte).nombre,
                                 descripcion_de(deporte, self._i18n))
        if self._tarjeta_studio is not None:
            self._tarjeta_studio.poner_textos(self._studio.nombre, self._studio.subtitulo())
        self._salir.setText(t("analisis.voltar" if self.parent() is not None
                              else "analisis.salir"))
        self._entrar.setText(t("analisis.entrar"))

    def _cambiar_idioma(self) -> None:
        codigo = self._idioma.currentData()
        if codigo and codigo != self._i18n.lang:
            self._i18n.set_lang(codigo)
            self._traducir()

    def _marcar(self, deporte: Optional[str]) -> None:
        self.deporte = deporte
        for d, tarjeta in self._tarjetas.items():
            tarjeta.marcar(d == deporte)
        if self._tarjeta_studio is not None:
            self._tarjeta_studio.marcar(deporte == self._studio.id)

    def _todas_las_tarjetas(self) -> list:
        return [*self._tarjetas.values(), *([self._tarjeta_studio] if self._tarjeta_studio else [])]

    def _orden(self) -> tuple[str, ...]:
        return self._deportes + ((self._studio.id,) if self._studio is not None else ())

    def _elegir(self, deporte: Optional[str]) -> None:
        if deporte not in self._orden():
            return
        self._marcar(deporte)
        identidad.ajustes().setValue(ULTIMO_DEPORTE, deporte)
        self.accept()

    def keyPressEvent(self, evento) -> None:
        tecla = evento.key()
        numero = tecla - Qt.Key_1
        orden = self._orden()
        if 0 <= numero < min(9, len(orden)):
            self._elegir(orden[numero])
        elif tecla in (Qt.Key_Return, Qt.Key_Enter):
            self._elegir(self.deporte)
        elif tecla in (Qt.Key_Left, Qt.Key_Right) and self.deporte in orden:
            i = orden.index(self.deporte)
            i = max(0, i - 1) if tecla == Qt.Key_Left else min(len(orden) - 1, i + 1)
            self._marcar(orden[i])
        else:
            super().keyPressEvent(evento)


def elegir_deporte(parent: Optional[QWidget] = None, marco=None) -> Optional[str]:
    deportes = catalogo.registrados()
    if not deportes:
        return None
    if len(deportes) == 1:
        return deportes[0]
    propio = studio()
    while True:
        pregunta = DialogoDeporte(_colores(deporte_preseleccionado()), parent)
        pregunta._marco = marco
        if pregunta.exec() != QDialog.DialogCode.Accepted:
            return None
        if propio is None or pregunta.deporte != propio.id:
            return pregunta.deporte
        elegido = propio.elegir(parent, marco)
        if elegido is not None:
            return elegido


def elegir_inicio(parent: Optional[QWidget] = None,
                  actual: Optional[str] = None) -> Optional[tuple[str, str]]:
    from karlos_core.views import dialogo_analisis
    previo = catalogo.activo().id if catalogo.registrados() else None
    estado = catalogo.CATALOGO.estado()
    varios = len(catalogo.registrados()) > 1
    marco = ic.MarcoInicio(parent)
    while True:
        deporte = elegir_deporte(parent, marco)
        if deporte is None:
            break
        catalogo.establecer(deporte)
        analisis = dialogo_analisis.elegir_al_inicio(
            _colores(deporte), parent, actual if deporte == previo else None, con_deporte=varios, marco=marco)
        if analisis == dialogo_analisis.VOLVER_AL_DEPORTE:
            continue
        if analisis is None:
            break
        marco.cerrar()
        return deporte, analisis
    marco.cerrar()
    catalogo.CATALOGO.reponer(estado)
    if previo is not None:
        catalogo.establecer(previo)
    return None
