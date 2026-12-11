from __future__ import annotations

import html

from karlos_core.formato import COMPETIDORES

from karlos_core.models.technique import AppColors
from karlos_core.views.theme import Palette, Typography, cargar_fuentes

def marca(nombre: str, color: str, acento: str) -> str:
    primero, _, resto = nombre.partition(" ")
    primero = primero.upper()
    texto = f"<span style='color:{color};'>{html.escape(primero)}</span>"
    if resto:
        texto += f" <span style='color:{Palette().text_secondary};'>{html.escape(resto)}</span>"
    return texto


def colores_interfaz() -> AppColors:
    p = Palette()
    return AppColors(background=p.bg_root, panel=p.surface_1, border=p.border_default,
                     text=p.text_primary, muted=p.text_secondary, aka=p.aka, ao=p.ao,
                     punch=p.text_secondary, kick=p.text_secondary, sweep=p.text_secondary,
                     state=p.accent, accent=p.accent, green=p.positive, yellow=p.accent,
                     border_hover=p.border_hover)


def estilo_boton(clase: str = "secundario") -> str:
    p = Palette()
    if clase == 'fantasma':
        return (f'QPushButton{{background:transparent;color:{p.text_secondary};border:none;'
                f'border-radius:{p.radius_control}px;padding:4px 12px;font-size:13px;font-weight:500;}}'
                f'QPushButton:hover{{background:{p.surface_2};color:{p.text_primary};}}')
    fondo = p.accent if clase == "primario" else "transparent"
    texto = p.text_on_accent if clase == "primario" else p.text_primary
    borde = p.accent if clase == "primario" else p.border_default
    return (f"QPushButton{{background:{fondo};color:{texto};border:1px solid {borde};"
            f"border-radius:{p.radius_control}px;padding:4px 12px;font-size:13px;font-weight:500;}}"
            f"QPushButton:hover{{background:{p.accent_hover if clase == 'primario' else p.surface_2};}}"
            f"QPushButton:disabled{{color:{p.text_disabled};background:transparent;}}")


def tecla(texto: str):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QLabel
    p = Palette()
    etiqueta = QLabel(texto)
    etiqueta.setFont(Typography.interfaz())
    etiqueta.setAlignment(Qt.AlignCenter)
    etiqueta.setFixedHeight(18)
    etiqueta.setMinimumWidth(18)
    etiqueta.setObjectName('keycap')
    return etiqueta


def configurar_fuente(app) -> None:
    app.setFont(Typography.interfaz())
    instalar_estilo(app)


def color_bgr(color: str) -> tuple[int, int, int]:
    from PySide6.QtGui import QColor
    c = QColor(color)
    return c.blue(), c.green(), c.red()


def color_qt(valor: str):
    from PySide6.QtGui import QColor
    if valor.startswith('rgba('):
        r, g, b, a = (float(v) for v in valor[5:-1].split(','))
        return QColor.fromRgbF(r / 255, g / 255, b / 255, a if a <= 1 else a / 255)
    return QColor(valor)


def poner_tecla(boton, texto: str) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QHBoxLayout
    fila = QHBoxLayout(boton)
    fila.setContentsMargins(8, 0, 8, 0)
    etiqueta = tecla(texto)
    etiqueta.setAttribute(Qt.WA_TransparentForMouseEvents)
    fila.addWidget(etiqueta)
    fila.addStretch()


_flechas_temporales = None


def flechas_qss() -> str:
    global _flechas_temporales
    from PySide6.QtCore import QDir, QTemporaryDir
    import qtawesome as qta
    if _flechas_temporales is None:
        _flechas_temporales = QTemporaryDir(QDir.tempPath() + "/karlos-controles-XXXXXX")
        for sentido, icono in (("down", "ph.caret-down"), ("up", "ph.caret-up")):
            qta.icon(icono, color=Palette().text_secondary).pixmap(12, 12).save(
                f"{_flechas_temporales.path()}/{sentido}.png")
    carpeta = _flechas_temporales.path()
    return f"""
    QComboBox::down-arrow, QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
        image:url("{carpeta}/down.png");width:12px;height:12px;
    }}
    QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
        image:url("{carpeta}/up.png");width:12px;height:12px;
    }}
    QSpinBox::up-button, QDoubleSpinBox::up-button {{
        subcontrol-origin:border;subcontrol-position:top right;width:22px;border:none;
    }}
    QSpinBox::down-button, QDoubleSpinBox::down-button {{
        subcontrol-origin:border;subcontrol-position:bottom right;width:22px;border:none;
    }}
    """


def material_qss(p: Palette) -> str:
    return f"""
    QWidget {{ outline:none; }}
    QPushButton {{background:transparent;border-radius:{p.radius_control}px;}}
    QPushButton[clase="primario"] {{background:{p.accent};color:{p.text_on_accent};}}
    QPushButton:focus, QComboBox:focus {{border-color:{p.border_default};outline:none;}}
    QWidget[teclado="true"]:focus {{border:1px solid {p.accent};}}
    QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
        background:{p.surface_2};border:1px solid {p.border_default};border-radius:{p.radius_control}px;}}
    QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QSpinBox:focus,
    QDoubleSpinBox:focus, QComboBox:focus {{border-color:{p.accent};}}
    QScrollArea, QListView, QTableView, QTreeView {{border:none;outline:none;}}
    QTableView, QTreeView, QListView {{font-size:{p.size_label}px;}}
    QScrollBar:vertical {{width:6px;background:transparent;margin:0;}}
    QScrollBar:horizontal {{height:6px;background:transparent;margin:0;}}
    QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{background:{p.scroll_thumb};border-radius:3px;}}
    QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover {{background:{p.scroll_hover};}}
    QScrollBar::add-page, QScrollBar::sub-page {{background:transparent;}}
    QSplitter::handle {{background:{p.border_subtle};}}
    QSplitter::handle:hover {{background:{p.border_hover};}}
    QMainWindow::separator {{background:transparent;width:5px;height:5px;}}
    QMainWindow::separator:hover {{background:{p.border_subtle};}}
    QToolTip {{background:{p.tooltip_fill};border:1px solid {p.tooltip_border};
        font-size:{p.size_meta}px;border-radius:4px;}}
    QDialog, QMessageBox, QInputDialog {{background:{p.dialog_fill};
        border:1px solid {p.dialog_border};border-radius:{p.radius_dialog}px;}}
    QDialog QLabel, QDialog QWidget {{background:transparent;}}
    """ + flechas_qss()


def hoja(dialogo, raiz, desplazable=False, pie=True):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLayout, QPushButton, QScrollArea, QVBoxLayout, QWidget
    p = Palette()
    minimo_original = dialogo.minimumSize()
    elementos = []
    while raiz.count():
        elementos.append(raiz.takeAt(0))
    if not elementos:
        return
    raiz.setContentsMargins(0, 0, 0, 0)
    raiz.setSpacing(0)
    dialogo.setStyleSheet(dialogo.styleSheet() +
        f"QDialog{{background:{p.dialog_fill};border:1px solid {p.dialog_border};border-radius:{p.radius_dialog}px;}}")

    def poner(layout, item):
        if item.widget() is not None:
            layout.addWidget(item.widget())
        elif item.layout() is not None:
            layout.addLayout(item.layout())
        else:
            layout.addItem(item)

    cabecera = QFrame()
    cabecera.setObjectName('cabeceraHoja')
    apariencia(cabecera, 'componentes_18')
    cabecera.setMinimumHeight(64)
    cab = QVBoxLayout(cabecera)
    cab.setContentsMargins(16, 20, 16, 16)
    poner(cab, elementos.pop(0))
    for titulo in cabecera.findChildren(QLabel):
        if titulo.font().pixelSize() >= p.size_title:
            apariencia(titulo, 'componentes_21')
    raiz.addWidget(cabecera)
    ultimo = elementos.pop() if pie and elementos else None
    while elementos and (elementos[0].spacerItem() is not None or
                          (elementos[0].widget() is not None and elementos[0].widget().maximumHeight() <= 1)):
        sobrante = elementos.pop(0)
        if sobrante.widget() is not None:
            sobrante.widget().hide()
    while elementos and elementos[-1].spacerItem() is not None:
        elementos.pop()
    cuerpo = QWidget()
    apariencia(cuerpo, 'componentes_19')
    contenido = QVBoxLayout(cuerpo)
    contenido.setContentsMargins(16, 16, 16, 16)
    contenido.setSpacing(p.space_12)
    contenido.setSizeConstraint(QLayout.SetMinimumSize)
    for item in elementos:
        poner(contenido, item)
    if desplazable:
        contenido.setSizeConstraint(QLayout.SetMinimumSize)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(cuerpo)
        raiz.addWidget(scroll, 1)
    else:
        raiz.addWidget(cuerpo, 1)
    if ultimo is not None:
        barra = QFrame()
        barra.setObjectName('pieHoja')
        apariencia(barra, 'componentes_20')
        acciones = QHBoxLayout(barra)
        acciones.setContentsMargins(16, 12, 16, 12)
        acciones.addStretch()
        poner(acciones, ultimo)
        for boton in barra.findChildren(QPushButton):
            boton.setStyleSheet('')
            clase(boton, 'clase', 'primario' if boton.isDefault() else 'fantasma')
            boton.setMinimumHeight(28)
        raiz.addWidget(barra)
    ordenar_tab(dialogo)
    contenido.activate()
    raiz.activate()
    dialogo.layout().activate()
    dialogo.setMinimumSize(minimo_original.expandedTo(dialogo.layout().totalMinimumSize()))


def instalar_estilo(app) -> None:
    from PySide6.QtCore import QEvent, QObject, Qt
    from PySide6.QtGui import QColor, QPalette
    from PySide6.QtWidgets import QAbstractScrollArea, QDialog, QProxyStyle, QPushButton, QStatusBar, QStyle, QTableView, QWidget
    if getattr(app, "_estilo_instrumento", None) is not None:
        return

    class Estilo(QProxyStyle):
        def drawPrimitive(self, elemento, opcion, pintor, widget=None):
            if elemento != QStyle.PE_FrameFocusRect:
                super().drawPrimitive(elemento, opcion, pintor, widget)

    class Foco(QObject):
        def eventFilter(self, objeto, evento):
            if evento.type() == QEvent.Show:
                if isinstance(objeto, QPushButton) and getattr(objeto, '_tinte', None) is None:
                    from karlos_core.views.animaciones import animar_control
                    animar_control(objeto)
                if isinstance(objeto, QStatusBar):
                    objeto.setSizeGripEnabled(False)
                if isinstance(objeto, QTableView):
                    objeto.verticalHeader().hide()
                if isinstance(objeto, QAbstractScrollArea):
                    objeto.setFrameShape(QAbstractScrollArea.NoFrame)
            elif evento.type() == QEvent.FocusIn and isinstance(objeto, QWidget):
                if objeto.isWindow() or isinstance(objeto, QDialog):
                    return False
                teclado = evento.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason, Qt.ShortcutFocusReason)
                objeto.setProperty("teclado", teclado)
                objeto.style().unpolish(objeto)
                objeto.style().polish(objeto)
                anillo = getattr(objeto, '_anillo_teclado', None)
                if teclado:
                    if anillo is None:
                        from PySide6.QtWidgets import QFrame
                        anillo = QFrame(objeto)
                        anillo.setAttribute(Qt.WA_TransparentForMouseEvents)
                        apariencia(anillo, 'componentes_22')
                        objeto._anillo_teclado = anillo
                    anillo.setGeometry(objeto.rect())
                    anillo.show()
                    anillo.raise_()
                elif anillo is not None:
                    anillo.hide()
            elif evento.type() == QEvent.FocusOut:
                anillo = getattr(objeto, '_anillo_teclado', None)
                if anillo is not None:
                    anillo.hide()
            elif evento.type() == QEvent.Resize:
                anillo = getattr(objeto, '_anillo_teclado', None)
                if anillo is not None:
                    anillo.setGeometry(objeto.rect())
            return False

    app._proxy_instrumento = Estilo("Fusion")
    app.setStyle(app._proxy_instrumento)
    paleta = app.palette()
    paleta.setColor(QPalette.Inactive, QPalette.Highlight, QColor(Palette().inactive_selection))
    paleta.setColor(QPalette.Active, QPalette.Highlight, QColor(Palette().accent_soft))
    app.setPalette(paleta)
    app._estilo_instrumento = Foco(app)
    app.installEventFilter(app._estilo_instrumento)


def titulo_windows(widget) -> None:
    import sys
    if sys.platform == "win32":
        try:
            import ctypes
            color = int(Palette().surface_1[1:], 16)
            color = ((color & 255) << 16) | (color & 65280) | (color >> 16)
            for atributo, valor in ((20, 1), (35, color)):
                dato = ctypes.c_int(valor)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    int(widget.winId()), atributo, ctypes.byref(dato), ctypes.sizeof(dato))
        except Exception:
            pass


def apariencia(widget, nombre):
    if widget.property('apariencia') == nombre:
        return
    widget.setProperty('apariencia', nombre)
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def clase(widget, nombre, valor=True):
    if widget.property(nombre) == valor:
        return
    widget.setProperty(nombre, valor)
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def boton(texto='', tipo='secundario', parent=None):
    from PySide6.QtCore import Qt, QSize
    from PySide6.QtWidgets import QPushButton
    control = QPushButton(texto, parent)
    control.setProperty('clase', tipo)
    control.setMinimumHeight(28)
    control.setIconSize(QSize(16, 16))
    control.setCursor(Qt.PointingHandCursor)
    control.setAutoDefault(False)
    return control


def pastilla(texto='', parent=None):
    from PySide6.QtWidgets import QLabel
    control = QLabel(texto, parent)
    control.setObjectName('pastilla')
    control.setFixedHeight(24)
    return control


def seccion(texto, parent=None):
    from PySide6.QtWidgets import QLabel
    control = QLabel(texto, parent)
    control.setObjectName('seccion')
    return control


def campo(texto, control, parent=None):
    from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel
    grupo = QWidget(parent)
    layout = QVBoxLayout(grupo)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(6)
    etiqueta = QLabel(texto)
    etiqueta.setObjectName('etiquetaCampo')
    etiqueta.setBuddy(control)
    layout.addWidget(etiqueta)
    layout.addWidget(control)
    return grupo


def opcion(texto, atajo, parent=None):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QHBoxLayout
    control = boton(texto, 'opcion', parent)
    control.setFixedHeight(36)
    fila = QHBoxLayout(control)
    fila.setContentsMargins(8, 0, 8, 0)
    keycap = tecla(atajo)
    keycap.setAttribute(Qt.WA_TransparentForMouseEvents)
    fila.addWidget(keycap)
    fila.addStretch()
    return control


from PySide6.QtWidgets import QFrame, QHBoxLayout


class ControlSegmentado(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('segmentado')
        self.fila = QHBoxLayout(self)
        self.fila.setContentsMargins(4, 4, 4, 4)
        self.fila.setSpacing(4)
        self.botones = []

    def agregar(self, texto):
        control = boton(texto, 'segmento', self)
        control.setCheckable(True)
        control.setAutoExclusive(True)
        self.fila.addWidget(control)
        self.botones.append(control)
        return control


class BarraCabecera(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('barraCabecera')
        self.setFixedHeight(44)
        self.fila = QHBoxLayout(self)
        self.fila.setContentsMargins(16, 0, 16, 0)
        self.fila.setSpacing(12)


def sistema_qss(p):
    return f'''
    QToolBar#cabeceraGlobal {{border:none;padding:0;margin:0;spacing:0;background:{p.bg_root};}}
    QToolBar#cabeceraGlobal::handle {{width:0;}}
    QLabel#marcaCabecera {{font-size:13px;font-weight:600;letter-spacing:1.5px;border:none;}}
    QDialog QLineEdit, QDialog QTextEdit, QDialog QPlainTextEdit, QDialog QComboBox, QDialog QSpinBox {{background:{p.surface_2};}}
    QDialog Tarjeta {{background:{p.surface_1};}}
    QDialog Tarjeta[seleccionado="true"] {{background:{p.surface_3};border-color:{p.accent};}}
    QFrame#barraCabecera {{background:{p.bg_root};border:none;border-bottom:1px solid {p.border_subtle};}}

    QLabel#keycap {{background:{p.surface_2};color:{p.text_secondary};border:1px solid {p.border_default};border-radius:4px;font-size:11px;font-weight:500;}}
    QLabel#pastilla {{background:{p.surface_2};color:{p.text_secondary};border:1px solid {p.border_default};border-radius:12px;padding:0 12px;font-size:11px;font-weight:500;}}
    QLabel#etiquetaCampo {{color:{p.text_secondary};font-size:12px;background:transparent;border:none;}}
    QLabel#seccion {{color:{p.text_secondary};font-size:11px;font-weight:600;letter-spacing:0.8px;background:transparent;border:none;}}
    QFrame#segmentado {{background:{p.surface_2};border:1px solid {p.border_default};border-radius:8px;}}
    QPushButton[clase="segmento"] {{border:none;background:transparent;}}
    QPushButton[clase="segmento"] {{background:transparent;color:{p.text_secondary};font-size:12px;padding:2px 0;border:none;}}
    QPushButton[clase="segmento"]:checked {{background:{p.surface_3};color:{p.text_primary};font-weight:600;}}
    QPushButton[clase="segmento"][seleccionado="true"] {{background:{p.surface_3};color:{p.text_primary};border-bottom:2px solid {p.accent};}}
    QPushButton[clase="segmento"]:hover {{background:{p.surface_3};color:{p.text_primary};}}
    QPushButton[clase="fantasma"], QPushButton[clase="icono"] {{background:transparent;border:1px solid transparent;color:{p.text_secondary};padding:4px 8px;}}
    QPushButton[clase="fantasma"]:hover, QPushButton[clase="icono"]:hover {{background:{p.surface_2};color:{p.text_primary};}}
    QPushButton[clase="fantasma"]:pressed, QPushButton[clase="icono"]:pressed {{background:{p.surface_3};}}
    QPushButton[clase="opcion"] {{background:transparent;color:{p.text_primary};border:1px solid transparent;border-radius:8px;text-align:left;padding:0 8px 0 40px;}}
    QPushButton[clase="opcion"]:hover {{background:{p.surface_2};}}
    QPushButton[clase="opcion"]:pressed {{background:{p.surface_3};}}
    QPushButton[clase="opcion"][seleccionado="true"] {{background:{p.surface_3};border:1px solid {p.accent};color:{p.text_primary};}}
    QFrame#videoContainer, QFrame#transporte {{background:transparent;border:none;}}
    QLabel#pantallaVideo {{background:transparent;color:{p.text_tertiary};border:none;}}
    QPushButton#reproducir {{background:{p.text_primary};border:1px solid transparent;border-radius:18px;padding:0;}}
    QPushButton#reproducir:hover {{background:{p.text_secondary};}}
    QPushButton#reproducir:pressed {{background:{p.text_tertiary};}}
    QPushButton[clase="marca"] {{padding:0 8px 0 32px;font-size:13px;border:1px solid {p.border_default};background:transparent;}}
    QPushButton[clase="marca"][compacto="true"] {{padding-right:4px;}}
    QPushButton[clase="marca"][pendiente="true"] {{background:{p.surface_3};color:{p.text_primary};border:1px solid {p.accent};}}
    QLabel#relojCombate {{color:{p.text_primary};font-size:18px;font-weight:600;background:transparent;border:none;}}
    QLabel#infoVideo, QLabel#pasadaVideo, QLabel#asaltoVideo {{color:{p.text_tertiary};font-size:11px;background:transparent;border:none;}}
    QLabel#marcadorVideo {{font-size:16px;font-weight:600;background:transparent;border:none;padding:0;}}
    QComboBox#velocidadVideo {{background:transparent;color:{p.text_secondary};border:1px solid transparent;padding:0;font-size:12px;}}
    QComboBox#velocidadVideo::drop-down {{width:0;border:none;}}
    QComboBox#velocidadVideo::down-arrow {{image:none;}}
    QSlider#volumenVideo {{background:transparent;border:none;}}
    QSlider#volumenVideo::groove:horizontal {{height:2px;background:{p.surface_3};border-radius:1px;}}
    QSlider#volumenVideo::handle:horizontal {{width:10px;height:10px;margin:-4px 0;background:{p.text_primary};border:none;border-radius:5px;}}
    QSlider#volumenVideo::sub-page:horizontal {{background:{p.text_tertiary};}}
    QFrame#bordeVideo[atleta="{COMPETIDORES[0]}"] {{background:transparent;border:2px solid {p.aka};border-radius:17px;}}
    QFrame#bordeVideo[atleta="{COMPETIDORES[1]}"] {{background:transparent;border:2px solid {p.ao};border-radius:17px;}}
    QLineEdit, QTextEdit, QPlainTextEdit, QDialog QLineEdit, QDialog QTextEdit, QDialog QPlainTextEdit {{border:1px solid {p.border_default};}}
    QLineEdit:hover, QTextEdit:hover, QPlainTextEdit:hover {{border-color:{p.border_hover};}}
    QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{border-color:{p.accent};}}
    QPushButton[teclado="true"]:focus, QComboBox[teclado="true"]:focus {{border:1px solid {p.accent};}}
    QPushButton:disabled, QToolButton:disabled {{color:{p.text_disabled};background:transparent;}}
    QToolButton {{background:transparent;color:{p.text_secondary};border:1px solid transparent;border-radius:8px;min-width:28px;min-height:28px;}}
    QToolButton:hover {{background:{p.surface_2};}}
    QToolButton:pressed {{background:{p.surface_3};}}
    QCheckBox::indicator:checked, QRadioButton::indicator:checked {{background:{p.accent};border-color:{p.accent};}}
    QSlider::sub-page:horizontal {{background:{p.text_tertiary};}}
    QSlider::handle:horizontal:hover {{background:{p.text_primary};}}
    QProgressBar::chunk {{background:{p.text_tertiary};}}
    QToolButton[teclado="true"]:focus {{border-color:{p.accent};}}
    Tarjeta {{background:{p.surface_1};border:1px solid {p.border_default};border-radius:12px;}}
    Tarjeta:hover {{border-color:{p.border_hover};}}
    Tarjeta[seleccionado="true"] {{background:{p.surface_3};border-color:{p.accent};}}
    Tarjeta QLabel {{background:transparent;border:none;color:{p.text_primary};}}
    QLabel#tituloTarjeta {{font-size:15px;font-weight:600;}}
    QFrame#cabeceraHoja {{background:transparent;border:none;border-bottom:1px solid {p.dialog_border};}}
    QFrame#pieHoja {{background:transparent;border:none;border-top:1px solid {p.dialog_border};}}
    QFrame#anilloTeclado {{background:transparent;border:1px solid {p.accent};border-radius:8px;}}
    QDialog#pasoStudio {{background:{p.bg_root};border:none;}}
    QLabel#tituloStudio {{color:{p.text_primary};font-size:22px;font-weight:600;background:transparent;border:none;}}
    QLabel#avisoStudio {{color:{p.accent};font-size:12px;font-weight:600;background:transparent;border:none;}}
    QLabel#notaStudio {{color:{p.text_secondary};font-size:12px;background:transparent;border:none;}}
    QListWidget#listaStudio {{background:{p.surface_1};border:1px solid {p.border_default};border-radius:8px;padding:4px;outline:none;}}
    QListWidget#listaStudio::item {{color:{p.text_primary};border:1px solid transparent;border-radius:8px;padding:6px 10px;min-height:22px;}}
    QListWidget#listaStudio::item:hover {{background:{p.surface_2};}}
    QListWidget#listaStudio::item:selected {{background:{p.surface_3};border:1px solid {p.accent};color:{p.text_primary};}}
    QListWidget#listaStudio:focus {{border:1px solid {p.border_hover};}}
    QTableWidget#tablaStudio {{background:{p.surface_1};border:1px solid {p.border_default};border-radius:8px;outline:none;gridline-color:{p.border_subtle};}}
    QTableWidget#tablaStudio::item {{padding:4px 8px;}}
    QTableWidget#tablaStudio::item:selected {{background:{p.surface_3};color:{p.text_primary};}}
    QTableWidget#tablaStudio:focus {{border:1px solid {p.border_hover};}}
    '''


def ordenar_tab(dialogo):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QScrollArea
    controles = []
    def recorrer(layout):
        if layout is None:
            return
        for i in range(layout.count()):
            item = layout.itemAt(i)
            if item.layout() is not None:
                recorrer(item.layout())
            widget = item.widget()
            if widget is None:
                continue
            if widget.focusPolicy() != Qt.NoFocus and not isinstance(widget, QScrollArea):
                controles.append(widget)
            if isinstance(widget, QScrollArea):
                recorrer(widget.widget().layout())
            else:
                recorrer(widget.layout())
    recorrer(dialogo.layout())
    for primero, siguiente in zip(controles, controles[1:]):
        dialogo.setTabOrder(primero, siguiente)
