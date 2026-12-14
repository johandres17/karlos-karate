from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QComboBox, QFrame, QHBoxLayout, QLabel,
                               QPushButton, QSizePolicy, QVBoxLayout)

from karlos_core import identidad
from karlos_core.models.technique import AppColors
from karlos_core.utils.i18n import I18n
from karlos_core.views.theme import Palette
from karlos_core.views.componentes import marca, tecla, boton, clase

ANCHO, ALTO = 1000, 480


def tamano() -> tuple[int, int]:
    ancho, alto = ANCHO, ALTO
    pantalla = QGuiApplication.primaryScreen()
    if pantalla is not None:
        libre = pantalla.availableGeometry()
        ancho = min(ancho, int(libre.width() * 0.92))
        alto = min(alto, int(libre.height() * 0.92))
    return ancho, alto


def qss_primario(c: AppColors) -> str:
    p = Palette()
    return (f"QPushButton{{background:{p.accent};color:{p.text_on_accent};font-size:{Palette().size_body}px;"
            f"font-weight:600;border:none;border-radius:{Palette().radius_control}px;padding:0 {Palette().medida_22}px;min-height:{Palette().medida_38}px;}}"
            f"QPushButton:hover{{background:{p.ippon_glow};}}"
            f"QPushButton:disabled{{background:{Palette().surface_2};"
            f"color:{Palette().text_disabled};}}")


def qss_fantasma(c: AppColors) -> str:
    return (f"QPushButton{{color:{c.muted};font-size:{Palette().size_body}px;background:transparent;"
            f"border:none;padding:0 {Palette().medida_10}px;min-height:{Palette().medida_38}px;}}"
            f"QPushButton:hover{{color:{c.text};}}")


def qss_idioma(c: AppColors) -> str:
    return (f"QComboBox{{background:transparent;color:{c.muted};border:none;"
            f"padding:{Palette().space_4}px {Palette().medida_6}px;font-size:{Palette().size_label}px;}}"
            f"QComboBox:hover{{color:{c.text};}}"
            f"QComboBox::drop-down{{border:none;width:{Palette().medida_14}px;}}"
            f"QComboBox QAbstractItemView{{background:{Palette().accent_soft};color:{c.text};"
            f"border:{Palette().medida_1}px solid {c.border};border-radius:{Palette().radius_control}px;padding:{Palette().space_4}px;"
            f"selection-background-color:{c.border};}}")


def etiqueta(texto: str, color: str, tamano: int, peso: int = 400,
             tracking: float = 0.0) -> QLabel:
    lbl = QLabel(texto)
    lbl.setStyleSheet(f"color:{color};font-size:{tamano}px;font-weight:{peso};"
                      f"letter-spacing:{tracking}px;background:transparent;border:none;")
    return lbl


def boton_primario(texto: str, c: AppColors) -> QPushButton:
    b = boton(texto, 'primario')
    b.setCursor(Qt.PointingHandCursor)
    b.setDefault(True)

    return b


def boton_fantasma(texto: str, c: AppColors) -> QPushButton:
    return boton(texto, 'fantasma')


def linea_de_marca(i18n: I18n) -> str:
    edicion = identidad.en_marcha()
    version = i18n.t("inicio.version", version=edicion.version)
    return f"{edicion.descriptor}  ·  {version}" if edicion.descriptor else version


class Cabecera:
    def __init__(self, c: AppColors, i18n: I18n, con_idioma: bool = True) -> None:
        self.layout = QHBoxLayout()
        self.layout.setSpacing(Palette().space_12)
        self.nombre = etiqueta(marca(identidad.en_marcha().nombre, c.text, c.accent),
                               c.text, 13, 600, 2.4)
        self.nombre.setTextFormat(Qt.RichText)
        self.layout.addWidget(self.nombre, 0, Qt.AlignVCenter)
        self.linea = etiqueta("", c.muted, 12)
        self.layout.addWidget(self.linea, 0, Qt.AlignVCenter)
        self.layout.addStretch(1)
        self.idioma: QComboBox | None = None
        if con_idioma:
            self.idioma = QComboBox()
            self.idioma.setCursor(Qt.PointingHandCursor)
            self.idioma.setFocusPolicy(Qt.ClickFocus)
            for codigo, nombre in i18n.LANGS.items():
                self.idioma.addItem(nombre, codigo)
            self.idioma.setCurrentIndex(max(0, self.idioma.findData(i18n.lang)))
            self.idioma.setStyleSheet(qss_idioma(c))
            self.layout.addWidget(self.idioma, 0, Qt.AlignVCenter)


class Tarjeta(QFrame):
    def __init__(self, tecla: str, colors: AppColors, parent=None) -> None:
        super().__init__(parent)
        self._c = colors
        self.elegida = False
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAttribute(Qt.WA_Hover, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self.setFixedHeight(96)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(Palette().space_8)

        cabeza = QHBoxLayout()
        cabeza.setSpacing(Palette().space_8)
        self.titulo = QLabel()
        self.titulo.setObjectName('tituloTarjeta')
        cabeza.addWidget(self.titulo)
        cabeza.addStretch(1)
        self.tecla = globals()["tecla"](tecla)
        self.tecla.setAlignment(Qt.AlignCenter)
        self.tecla.setFixedSize(Palette().medida_18, Palette().medida_18)
        cabeza.addWidget(self.tecla)
        lay.addLayout(cabeza)

        self.subtitulo = QLabel()
        self.subtitulo.setWordWrap(True)
        self.subtitulo.setTextFormat(Qt.PlainText)
        lay.addWidget(self.subtitulo)
        lay.addStretch(1)
        from karlos_core.views.animaciones import aparecer, animar_control
        aparecer(self)
        animar_control(self)
        self._pintar()

    def poner_textos(self, titulo: str, subtitulo: str) -> None:
        self.titulo.setText(titulo)
        self.subtitulo.setText(subtitulo)
        self._pintar()

    def marcar(self, elegida: bool) -> None:
        self.elegida = elegida
        self._pintar()

    def _pintar(self) -> None:
        clase(self, 'seleccionado', self.elegida)

    def mousePressEvent(self, event) -> None:
        self.clicked()

    def clicked(self) -> None:
        pass


class MarcoInicio:
    def __init__(self, parent=None):
        from PySide6.QtWidgets import QDialog
        self.ventana = QDialog(parent)
        self.ventana.setModal(True)
        self.ventana.setWindowTitle(identidad.en_marcha().nombre)
        self.ventana.setFixedSize(*tamano())
        self.layout = QVBoxLayout(self.ventana)
        self.layout.setContentsMargins(Palette().medida_0, Palette().medida_0, Palette().medida_0, Palette().medida_0)
        self.actual = None

    def ejecutar(self, paso):
        from PySide6.QtCore import QEventLoop
        anterior = self.actual
        self.actual = paso
        paso.setParent(self.ventana, Qt.Widget)
        paso.setModal(False)
        self.layout.addWidget(paso)
        if anterior is not None:
            self.layout.removeWidget(anterior)
            anterior.hide()
        bucle = QEventLoop()
        paso.finished.connect(bucle.quit)
        self.ventana.rejected.connect(paso.reject)
        paso.show()
        self.ventana.show()
        bucle.exec()
        self.ventana.rejected.disconnect(paso.reject)
        paso.finished.disconnect(bucle.quit)
        return paso.result()

    def cerrar(self):
        self.ventana.close()
