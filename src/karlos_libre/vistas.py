from __future__ import annotations

import copy
from pathlib import Path
from typing import Callable, Optional

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QAction, QKeySequence, QShortcut, QUndoCommand, QUndoStack
from PySide6.QtWidgets import (QAbstractItemView, QAbstractSpinBox, QCheckBox, QComboBox,
                               QDialog, QFileDialog, QGridLayout, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                               QPlainTextEdit, QSizePolicy, QSpinBox, QStyledItemDelegate,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from karlos_core.utils.i18n import I18n
from karlos_core.views import inicio_comun as ic
from karlos_core.views.componentes import (apariencia, boton, campo, clase, colores_interfaz,
                                           hoja, ordenar_tab, seccion)
from karlos_core.views.theme import Palette, Typography
from karlos_libre import almacen
from karlos_libre import protocolo as pr
from karlos_libre.arbol import paso_de_nivel

ALTO_MINIMO = 32


def _t(clave: str, **kw) -> str:
    return I18n().t(clave, **kw)


def _texto_de_rechazo(r: pr.Rechazo) -> str:
    return _t(r.clave, **r.datos)


def _boton(texto: str = "", tipo: str = "secundario") -> "QWidget":
    control = boton(texto, tipo)
    control.setMinimumHeight(ALTO_MINIMO)
    return control


class _SinDeshacerPropio(QObject):
    def eventFilter(self, objeto, evento) -> bool:
        if evento.type() == QEvent.ShortcutOverride and (
                evento.matches(QKeySequence.Undo) or evento.matches(QKeySequence.Redo)):
            evento.ignore()
            return True
        return False


class _Instantanea(QUndoCommand):
    def __init__(self, editor: "EditorProtocolo", antes: dict, despues: dict, fusion: str) -> None:
        super().__init__()
        self._editor = editor
        self._antes = antes
        self._despues = despues
        self._fusion = fusion
        self._primera = True

    def id(self) -> int:
        return 7311 if self._fusion else -1

    def mergeWith(self, otro) -> bool:
        if not isinstance(otro, _Instantanea) or not self._fusion or otro._fusion != self._fusion:
            return False
        self._despues = otro._despues
        return True

    def redo(self) -> None:
        if self._primera:
            self._primera = False
            self._editor._poner(self._despues, pintar=False)
            return
        self._editor._poner(self._despues)

    def undo(self) -> None:
        self._editor._poner(self._antes)


class _Papeles(QStyledItemDelegate):
    def createEditor(self, padre, opcion, indice):
        combo = QComboBox(padre)
        for papel in pr.PAPELES:
            combo.addItem(_t(f"studio.papel_{papel}"), papel)
        return combo

    def setEditorData(self, editor, indice):
        papel = indice.data(Qt.UserRole) or ""
        editor.setCurrentIndex(max(0, editor.findData(papel)))

    def setModelData(self, editor, modelo, indice):
        modelo.setData(indice, editor.currentData(), Qt.UserRole)
        modelo.setData(indice, editor.currentText(), Qt.DisplayRole)


class _Puntos(QStyledItemDelegate):
    def createEditor(self, padre, opcion, indice):
        caja = QSpinBox(padre)
        caja.setRange(0, 99)
        caja.setFont(Typography.numerica())
        return caja

    def setEditorData(self, editor, indice):
        editor.setValue(int(indice.data(Qt.UserRole) or 0))

    def setModelData(self, editor, modelo, indice):
        modelo.setData(indice, int(editor.value()), Qt.UserRole)
        modelo.setData(indice, str(int(editor.value())), Qt.DisplayRole)


class EditorProtocolo(QDialog):
    def __init__(self, protocolo: Optional[dict] = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{_t('studio.protocolo')} · Studio")
        self.setModal(True)
        self.guardado: Optional[dict] = None
        base = pr.normalizar(protocolo or pr.nuevo())
        base.pop("fingerprint", None)
        self._origen = copy.deepcopy(base)
        self._usado = bool(base.get("id")) and almacen.protegida(base)
        self._p = base
        self._nivel = 0
        self._pintando = False
        self._pila = QUndoStack(self)
        self._filtro = _SinDeshacerPropio(self)
        self._construir()
        self._pila.cleanChanged.connect(lambda _limpia: self._validar())
        self._pila.canUndoChanged.connect(self._deshacer.setEnabled)
        self._pila.canRedoChanged.connect(self._rehacer.setEnabled)
        self._deshacer.setEnabled(False)
        self._rehacer.setEnabled(False)
        self._pintar()
        self._ajustar_tamano()

    def _ajustar_tamano(self) -> None:
        from PySide6.QtGui import QGuiApplication
        ancho, alto = 1240, 840
        pantalla = QGuiApplication.primaryScreen()
        if pantalla is not None:
            libre = pantalla.availableGeometry()
            ancho = min(ancho, int(libre.width() * 0.95))
            alto = min(alto, int(libre.height() * 0.92))
        self.resize(ancho, alto)

    def _linea(self) -> QLineEdit:
        control = QLineEdit()
        control.setMinimumHeight(ALTO_MINIMO)
        control.installEventFilter(self._filtro)
        return control

    def _numero(self, minimo: int, maximo: int) -> QSpinBox:
        caja = QSpinBox()
        caja.setRange(minimo, maximo)
        caja.setMinimumHeight(ALTO_MINIMO)
        caja.setFont(Typography.numerica())
        caja.setButtonSymbols(QAbstractSpinBox.NoButtons)
        caja.installEventFilter(self._filtro)
        caja.lineEdit().installEventFilter(self._filtro)
        return caja

    def _construir(self) -> None:
        p = Palette()
        raiz = QVBoxLayout(self)
        cabeza = QHBoxLayout()
        self._titulo = QLabel()
        apariencia(self._titulo, 'componentes_21')
        cabeza.addWidget(self._titulo)
        cabeza.addStretch(1)
        self._version = QLabel()
        self._version.setObjectName("notaStudio")
        self._version.setFont(Typography.numerica())
        cabeza.addWidget(self._version)
        raiz.addLayout(cabeza)

        cuerpo = QHBoxLayout()
        cuerpo.setSpacing(p.space_24)

        general = QVBoxLayout()
        general.setSpacing(p.space_12)
        self._nombre = self._linea()
        self._nombre.textEdited.connect(lambda v: self._cambiar(lambda q: q.__setitem__("name", v), "name"))
        general.addWidget(campo(_t("studio.nombre"), self._nombre))
        competidores = QHBoxLayout()
        competidores.setSpacing(p.space_8)
        self._competidores = []
        for i, clave in enumerate(("studio.competidor_1", "studio.competidor_2")):
            control = self._linea()
            control.textEdited.connect(lambda v, i=i: self._cambiar(
                lambda q: q["competitors"].__setitem__(i, v), f"comp{i}"))
            competidores.addWidget(campo(_t(clave), control))
            self._competidores.append(control)
        general.addLayout(competidores)
        asaltos = QHBoxLayout()
        asaltos.setSpacing(p.space_8)
        self._asaltos = self._numero(1, pr.MAX_ASALTOS)
        self._asaltos.valueChanged.connect(lambda v: self._cambiar(
            lambda q: q["rounds"].__setitem__("count", int(v)), "rounds"))
        self._duracion = self._numero(1, pr.MAX_DURACION_S)
        self._duracion.valueChanged.connect(lambda v: self._cambiar(
            lambda q: q["rounds"].__setitem__("duration_s", int(v)), "duration"))
        asaltos.addWidget(campo(_t("studio.asaltos"), self._asaltos))
        asaltos.addWidget(campo(_t("studio.duracion"), self._duracion))
        general.addLayout(asaltos)
        self._paradas = QPlainTextEdit()
        self._paradas.setTabChangesFocus(True)
        self._paradas.setMinimumHeight(88)
        self._paradas.installEventFilter(self._filtro)
        self._paradas.textChanged.connect(self._paradas_cambiadas)
        general.addWidget(campo(_t("studio.paradas"), self._paradas))
        general.addWidget(seccion(_t("studio.estados").upper()))
        estados = QGridLayout()
        estados.setHorizontalSpacing(p.space_8)
        estados.setVerticalSpacing(p.space_8)
        self._estados = {}
        for n, estado in enumerate(pr.ESTADOS):
            control = self._linea()
            control.textEdited.connect(lambda v, e=estado: self._cambiar(
                lambda q: q["states"].__setitem__(e, v), f"state:{e}"))
            control.setToolTip(estado)
            estados.addWidget(campo(f"{n + 1} · {estado.replace('_', '-')}", control), n // 2, n % 2)
            self._estados[estado] = control
        general.addLayout(estados)
        general.addStretch(1)
        envoltura = QWidget()
        envoltura.setLayout(general)
        envoltura.setFixedWidth(300)
        cuerpo.addWidget(envoltura)

        niveles = QVBoxLayout()
        niveles.setSpacing(p.space_8)
        niveles.addWidget(seccion(_t("studio.niveles").upper()))
        self._lista = QListWidget()
        self._lista.setObjectName("listaStudio")
        self._lista.setMinimumHeight(96)
        self._lista.setMaximumHeight(168)
        self._lista.currentRowChanged.connect(self._elegir_nivel)
        self._lista.installEventFilter(self)
        niveles.addWidget(self._lista)
        botones = QHBoxLayout()
        botones.setSpacing(p.space_8)
        self._anadir_nivel = _boton(_t("studio.anadir"))
        self._anadir_nivel.clicked.connect(self._nuevo_nivel)
        self._quitar_nivel = _boton(_t("studio.quitar"), "fantasma")
        self._quitar_nivel.clicked.connect(self._borrar_nivel)
        self._subir_nivel = _boton(_t("studio.subir"), "fantasma")
        self._subir_nivel.clicked.connect(lambda: self._mover_nivel(-1))
        self._bajar_nivel = _boton(_t("studio.bajar"), "fantasma")
        self._bajar_nivel.clicked.connect(lambda: self._mover_nivel(1))
        for b in (self._anadir_nivel, self._quitar_nivel, self._subir_nivel, self._bajar_nivel):
            botones.addWidget(b)
        botones.addStretch(1)
        niveles.addLayout(botones)

        self._pregunta = self._linea()
        self._pregunta.textEdited.connect(lambda v: self._cambiar(
            lambda q: q["levels"][self._nivel].__setitem__("question", v), f"question:{self._nivel}"))
        self._campo_pregunta = campo(_t("studio.pregunta"), self._pregunta)
        niveles.addWidget(self._campo_pregunta)
        condicion = QHBoxLayout()
        condicion.setSpacing(p.space_8)
        self._condicion = QComboBox()
        self._condicion.setMinimumHeight(ALTO_MINIMO)
        self._condicion.activated.connect(self._condicion_elegida)
        self._campo_condicion = campo(_t("studio.preguntar"), self._condicion)
        condicion.addWidget(self._campo_condicion, 1)
        self._puntua = QCheckBox(_t("studio.con_puntos"))
        self._puntua.setMinimumHeight(ALTO_MINIMO)
        self._puntua.toggled.connect(self._puntua_cambiado)
        condicion.addWidget(self._puntua, 0, Qt.AlignBottom)
        niveles.addLayout(condicion)
        self._cuando = QListWidget()
        self._cuando.setObjectName("listaStudio")
        self._cuando.setMaximumHeight(84)
        self._cuando.itemChanged.connect(self._cuando_cambiado)
        niveles.addWidget(self._cuando)

        self._rotulo_opciones = seccion(_t("studio.opciones").upper())
        niveles.addWidget(self._rotulo_opciones)
        self._tabla = QTableWidget(0, 2)
        self._tabla.setObjectName("tablaStudio")
        self._tabla.setTabKeyNavigation(False)
        self._tabla.verticalHeader().setVisible(False)
        self._tabla.verticalHeader().setDefaultSectionSize(ALTO_MINIMO + 2)
        self._tabla.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self._tabla.horizontalHeader().setSectionResizeMode(1, QHeaderView.Fixed)
        self._tabla.setColumnWidth(1, 140)
        self._tabla.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._tabla.setSelectionMode(QAbstractItemView.SingleSelection)
        self._tabla.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed
                                    | QAbstractItemView.AnyKeyPressed)
        self._papeles = _Papeles(self._tabla)
        self._puntos = _Puntos(self._tabla)
        self._tabla.itemChanged.connect(self._opcion_cambiada)
        self._tabla.installEventFilter(self)
        self._tabla.setMinimumHeight((ALTO_MINIMO + 2) * 4 + ALTO_MINIMO)
        niveles.addWidget(self._tabla, 1)
        botones_o = QHBoxLayout()
        botones_o.setSpacing(p.space_8)
        self._anadir_opcion = _boton(_t("studio.anadir"))
        self._anadir_opcion.clicked.connect(self._nueva_opcion)
        self._quitar_opcion = _boton(_t("studio.quitar"), "fantasma")
        self._quitar_opcion.clicked.connect(self._borrar_opcion)
        self._subir_opcion = _boton(_t("studio.subir"), "fantasma")
        self._subir_opcion.clicked.connect(lambda: self._mover_opcion(-1))
        self._bajar_opcion = _boton(_t("studio.bajar"), "fantasma")
        self._bajar_opcion.clicked.connect(lambda: self._mover_opcion(1))
        for b in (self._anadir_opcion, self._quitar_opcion, self._subir_opcion, self._bajar_opcion):
            botones_o.addWidget(b)
        botones_o.addStretch(1)
        niveles.addLayout(botones_o)
        cuerpo.addLayout(niveles, 1)

        vista = QVBoxLayout()
        vista.setSpacing(p.space_8)
        vista.addWidget(seccion(_t("studio.vista_previa").upper()))
        from karlos_core.views.guided_panel import GuidedPanel
        self.panel = GuidedPanel(colores_interfaz())
        self.panel.setFocusPolicy(Qt.NoFocus)
        for hijo in self.panel.findChildren(QWidget):
            hijo.setFocusPolicy(Qt.NoFocus)
        vista.addWidget(self.panel, 1)
        envoltura_v = QWidget()
        envoltura_v.setLayout(vista)
        envoltura_v.setFixedWidth(320)
        cuerpo.addWidget(envoltura_v)
        contenedor = QWidget()
        contenedor.setLayout(cuerpo)
        raiz.addWidget(contenedor, 1)

        pie = QHBoxLayout()
        pie.setSpacing(p.space_8)
        self._aviso = QLabel()
        self._aviso.setObjectName("avisoStudio")
        self._aviso.setTextFormat(Qt.PlainText)
        pie.addWidget(self._aviso, 1)
        self._deshacer = _boton(_t("studio.deshacer"), "fantasma")
        self._deshacer.setToolTip(QKeySequence(QKeySequence.Undo).toString(QKeySequence.NativeText))
        self._deshacer.clicked.connect(self._pila.undo)
        self._rehacer = _boton(_t("studio.rehacer"), "fantasma")
        self._rehacer.setToolTip(QKeySequence(QKeySequence.Redo).toString(QKeySequence.NativeText))
        self._rehacer.clicked.connect(self._pila.redo)
        self._cancelar = _boton(_t("studio.cancelar"), "fantasma")
        self._cancelar.clicked.connect(self.reject)
        self._guardar = _boton(_t("studio.guardar"), "primario")
        self._guardar.setDefault(True)
        self._guardar.clicked.connect(self._guardar_y_cerrar)
        for b in (self._deshacer, self._rehacer, self._cancelar, self._guardar):
            pie.addWidget(b)
        raiz.addLayout(pie)
        hoja(self, raiz)
        self._guardar.setDefault(False)
        self._guardar.setAutoDefault(False)
        clase(self._guardar, 'clase', 'primario')
        for b in (self._deshacer, self._rehacer, self._cancelar, self._guardar):
            b.setMinimumHeight(ALTO_MINIMO)
        self._aviso.parentWidget().layout().setStretch(0, 0)

        for secuencia, accion in ((QKeySequence.Undo, self._pila.undo),
                                  (QKeySequence.Redo, self._pila.redo),
                                  (QKeySequence.Save, self._guardar_y_cerrar)):
            atajo = QAction(self)
            atajo.setShortcut(secuencia)
            atajo.setShortcutContext(Qt.WindowShortcut)
            atajo.triggered.connect(accion)
            self.addAction(atajo)
        rehacer_y = QShortcut(QKeySequence("Ctrl+Y"), self)
        rehacer_y.activated.connect(self._pila.redo)
        ordenar_tab(self)

    def eventFilter(self, objeto, evento) -> bool:
        if evento.type() == QEvent.KeyPress:
            tecla = evento.key()
            mover = evento.modifiers() & Qt.AltModifier
            if objeto is self._lista:
                if mover and tecla in (Qt.Key_Up, Qt.Key_Down):
                    self._mover_nivel(-1 if tecla == Qt.Key_Up else 1)
                    return True
                if tecla == Qt.Key_Insert:
                    self._nuevo_nivel()
                    return True
                if tecla == Qt.Key_Delete:
                    self._borrar_nivel()
                    return True
            if objeto is self._tabla and self._tabla.state() != QAbstractItemView.EditingState:
                if mover and tecla in (Qt.Key_Up, Qt.Key_Down):
                    self._mover_opcion(-1 if tecla == Qt.Key_Up else 1)
                    return True
                if tecla == Qt.Key_Insert:
                    self._nueva_opcion()
                    return True
                if tecla == Qt.Key_Delete:
                    self._borrar_opcion()
                    return True
        return super().eventFilter(objeto, evento)

    @property
    def protocolo(self) -> dict:
        return copy.deepcopy(self._p)

    def _cambiar(self, funcion: Callable[[dict], None], fusion: str = "") -> None:
        if self._pintando:
            return
        antes = copy.deepcopy(self._p)
        despues = copy.deepcopy(self._p)
        funcion(despues)
        if despues == antes:
            return
        self._pila.push(_Instantanea(self, antes, despues, fusion))

    def _poner(self, protocolo: dict, pintar: bool = True) -> None:
        self._p = copy.deepcopy(protocolo)
        self._nivel = min(self._nivel, max(0, len(self._p["levels"]) - 1))
        if pintar:
            self._pintar()
        else:
            self._pintar_lista()
            self._pintar_previa()
            self._validar()

    def _poner_texto(self, control, texto: str) -> None:
        if control.text() != texto:
            control.setText(texto)

    def _pintar(self) -> None:
        self._pintando = True
        try:
            p = self._p
            self._titulo.setText(p["name"] or _t("studio.protocolo"))
            self._version.setText(_t("studio.version", n=str(p["version"])))
            self._poner_texto(self._nombre, p["name"])
            for control, valor in zip(self._competidores, p["competitors"]):
                self._poner_texto(control, valor)
            self._asaltos.setValue(int(p["rounds"]["count"] or 1))
            self._duracion.setValue(int(p["rounds"]["duration_s"] or 1))
            texto = "\n".join(p["stops"])
            if self._paradas.toPlainText().strip("\n") != texto:
                self._paradas.setPlainText(texto)
            for estado, control in self._estados.items():
                self._poner_texto(control, p["states"].get(estado, ""))
            self._pintar_lista()
            self._pintar_nivel()
        finally:
            self._pintando = False
        self._pintar_previa()
        self._validar()

    def _pintar_lista(self) -> None:
        anterior = self._pintando
        self._pintando = True
        try:
            self._lista.blockSignals(True)
            self._lista.clear()
            for i, nivel in enumerate(self._p["levels"]):
                marca = f"  · {_t('studio.marca_condicion')}" if nivel.get("when") else ""
                puntos = (f"  · {_t('studio.marca_puntos')}"
                          if (self._p.get("points") or {}).get("level") == nivel["id"] else "")
                self._lista.addItem(f"{i + 1}   {nivel['question'] or '…'}{marca}{puntos}")
            self._lista.setCurrentRow(self._nivel)
            self._lista.blockSignals(False)
            self._titulo.setText(self._p["name"] or _t("studio.protocolo"))
        finally:
            self._pintando = anterior

    def _pintar_nivel(self) -> None:
        anterior = self._pintando
        self._pintando = True
        try:
            p = self._p
            i = self._nivel
            nivel = p["levels"][i] if p["levels"] else None
            hay = nivel is not None
            for control in (self._pregunta, self._condicion, self._puntua, self._tabla,
                            self._anadir_opcion, self._quitar_opcion, self._subir_opcion,
                            self._bajar_opcion, self._quitar_nivel):
                control.setEnabled(hay)
            self._subir_nivel.setEnabled(hay and i > 0)
            self._bajar_nivel.setEnabled(hay and i < len(p["levels"]) - 1)
            self._anadir_nivel.setEnabled(len(p["levels"]) < pr.MAX_NIVELES)
            if not hay:
                self._tabla.setRowCount(0)
                return
            self._campo_pregunta.findChild(QLabel, "etiquetaCampo").setText(
                f"{_t('studio.nivel_n', n=str(i + 1))} · {_t('studio.pregunta')}")
            self._poner_texto(self._pregunta, nivel["question"])
            self._condicion.clear()
            self._condicion.addItem(_t("studio.siempre"), "")
            for j in range(i):
                anterior_n = p["levels"][j]
                texto = f"{_t('studio.solo_si', n=str(j + 1))} · {anterior_n['question'] or '…'}"
                self._condicion.addItem(texto, anterior_n["id"])
            cuando = nivel.get("when") or {}
            self._condicion.setCurrentIndex(max(0, self._condicion.findData(cuando.get("level", ""))))
            self._condicion.setEnabled(i > 0)
            self._campo_condicion.setVisible(i > 0)
            self._cuando.blockSignals(True)
            self._cuando.clear()
            origen = pr.nivel_de(p, cuando.get("level", "")) if cuando else None
            if origen is not None and origen < i:
                for o in p["levels"][origen]["options"]:
                    item = QListWidgetItem(o["label"] or "…")
                    item.setData(Qt.UserRole, o["id"])
                    item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable)
                    item.setCheckState(Qt.Checked if o["id"] in cuando.get("options", [])
                                       else Qt.Unchecked)
                    self._cuando.addItem(item)
            self._cuando.setVisible(origen is not None)
            self._cuando.blockSignals(False)
            puntua = (p.get("points") or {}).get("level") == nivel["id"]
            self._puntua.setChecked(puntua)
            self._pintar_tabla(nivel, i, puntua)
        finally:
            self._pintando = anterior

    def _pintar_tabla(self, nivel: dict, i: int, puntua: bool) -> None:
        tabla = self._tabla
        fila_actual = max(0, tabla.currentRow())
        tabla.blockSignals(True)
        con_segunda = i == 0 or puntua
        tabla.setColumnHidden(1, not con_segunda)
        segunda = _t("studio.papel") if i == 0 else _t("studio.puntos")
        tabla.setHorizontalHeaderLabels([_t("studio.opcion"), segunda])
        tabla.setItemDelegateForColumn(1, self._papeles if i == 0 else self._puntos)
        tabla.setRowCount(len(nivel["options"]))
        valores = (self._p.get("points") or {}).get("values", {})
        for fila, o in enumerate(nivel["options"]):
            etiqueta = QTableWidgetItem(o["label"])
            etiqueta.setData(Qt.UserRole, o["id"])
            tabla.setItem(fila, 0, etiqueta)
            if i == 0:
                papel = o.get("role", "")
                celda = QTableWidgetItem(_t(f"studio.papel_{papel}") if papel in pr.PAPELES else "")
                celda.setData(Qt.UserRole, papel)
            else:
                valor = int(valores.get(o["id"], 0) or 0)
                celda = QTableWidgetItem(str(valor))
                celda.setData(Qt.UserRole, valor)
                celda.setFont(Typography.numerica())
                celda.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            tabla.setItem(fila, 1, celda)
        if nivel["options"]:
            tabla.setCurrentCell(min(fila_actual, len(nivel["options"]) - 1), 0)
        tabla.blockSignals(False)
        tope = pr.max_opciones(self._p, i)
        self._anadir_opcion.setEnabled(len(nivel["options"]) < tope)

    def _pintar_previa(self) -> None:
        p = pr.normalizar(self._p)
        if not p["levels"]:
            self.panel.ocultar()
            return
        i = min(self._nivel, len(p["levels"]) - 1)
        for o in p["levels"][i]["options"]:
            o["label"] = o["label"] or "…"
        paso = paso_de_nivel(p, i)
        self.panel.mostrar_paso(paso.pregunta or "…", paso.opciones, i + 1, len(p["levels"]),
                                _t("guia.accion"), [], ())
        for hijo in self.panel.findChildren(QWidget):
            hijo.setFocusPolicy(Qt.NoFocus)

    def _validar(self) -> list:
        rechazos = pr.validar(self._p)
        cambiado = pr.normalizar(self._p) != pr.normalizar(self._origen)
        if rechazos:
            self._aviso.setText(_texto_de_rechazo(rechazos[0]))
        elif self._usado and cambiado:
            ultima = max((v["version"] for v in almacen.versiones(self._p["id"])),
                         default=self._p["version"])
            self._aviso.setText(_t("studio.nueva_version", n=str(ultima + 1)))
        else:
            self._aviso.setText(_t("studio.listo") if cambiado or not self._p.get("id") else "")
        self._guardar.setEnabled(not rechazos)
        return rechazos

    def _elegir_nivel(self, fila: int) -> None:
        if fila < 0 or self._pintando:
            return
        self._nivel = fila
        if self._lista.currentRow() != fila:
            self._lista.blockSignals(True)
            self._lista.setCurrentRow(fila)
            self._lista.blockSignals(False)
        self._pintar_nivel()
        self._pintar_previa()

    def _nuevo_nivel(self) -> None:
        if len(self._p["levels"]) >= pr.MAX_NIVELES:
            return
        destino = len(self._p["levels"])

        def poner(q):
            q["levels"].append({"id": pr.id_temporal(q), "question": "", "options": []})
        self._cambiar(poner)
        self._nivel = destino
        self._pintar()
        self._pregunta.setFocus()

    def _borrar_nivel(self) -> None:
        if not self._p["levels"]:
            return
        i = self._nivel

        def quitar(q):
            fuera = q["levels"].pop(i)
            for n in q["levels"]:
                if (n.get("when") or {}).get("level") == fuera["id"]:
                    n.pop("when", None)
            if (q.get("points") or {}).get("level") == fuera["id"]:
                q["points"] = None
        self._cambiar(quitar)
        self._nivel = max(0, min(i, len(self._p["levels"]) - 1))
        self._pintar()

    def _mover_nivel(self, paso: int) -> None:
        i = self._nivel
        j = i + paso
        if not 0 <= j < len(self._p["levels"]):
            return

        def mover(q):
            q["levels"][i], q["levels"][j] = q["levels"][j], q["levels"][i]
            if j == 0 or i == 0:
                for o in q["levels"][0]["options"]:
                    o.setdefault("role", "attack")
                q["levels"][0].pop("when", None)
        self._cambiar(mover)
        self._nivel = j
        self._pintar()

    def _condicion_elegida(self, indice: int) -> None:
        origen = self._condicion.itemData(indice) or ""
        i = self._nivel

        def poner(q):
            if not origen:
                q["levels"][i].pop("when", None)
            elif (q["levels"][i].get("when") or {}).get("level") != origen:
                q["levels"][i]["when"] = {"level": origen, "options": []}
        self._cambiar(poner)
        self._pintar()

    def _cuando_cambiado(self, _item) -> None:
        if self._pintando:
            return
        elegidas = [self._cuando.item(k).data(Qt.UserRole) for k in range(self._cuando.count())
                    if self._cuando.item(k).checkState() == Qt.Checked]
        i = self._nivel

        def poner(q):
            if q["levels"][i].get("when"):
                q["levels"][i]["when"]["options"] = elegidas
        self._cambiar(poner)
        self._pintar_lista()
        self._pintar_previa()
        self._validar()

    def _puntua_cambiado(self, marcado: bool) -> None:
        if self._pintando:
            return
        i = self._nivel

        def poner(q):
            nivel = q["levels"][i]
            if marcado:
                q["points"] = {"level": nivel["id"],
                               "values": {o["id"]: 0 for o in nivel["options"]}}
            elif (q.get("points") or {}).get("level") == nivel["id"]:
                q["points"] = None
        self._cambiar(poner)
        self._pintar()

    def _paradas_cambiadas(self) -> None:
        if self._pintando:
            return
        lineas = [x for x in self._paradas.toPlainText().split("\n")]
        while lineas and not lineas[-1].strip():
            lineas.pop()
        self._cambiar(lambda q: q.__setitem__("stops", [x.strip() for x in lineas]), "stops")
        self._pintar_nivel()
        self._pintar_previa()

    def _opcion_cambiada(self, item: QTableWidgetItem) -> None:
        if self._pintando:
            return
        i = self._nivel
        fila = item.row()
        columna = item.column()
        texto = item.text()
        dato = item.data(Qt.UserRole)

        def poner(q):
            opcion = q["levels"][i]["options"][fila]
            if columna == 0:
                opcion["label"] = texto
            elif i == 0:
                opcion["role"] = str(dato or "")
            else:
                puntos = q.get("points") or {"level": q["levels"][i]["id"], "values": {}}
                puntos["values"][opcion["id"]] = int(dato or 0)
                q["points"] = puntos
        self._cambiar(poner, f"option:{i}:{fila}:{columna}")
        self._pintar_lista()
        self._pintar_previa()
        self._validar()

    def _nueva_opcion(self) -> None:
        if not self._p["levels"]:
            return
        i = self._nivel
        if len(self._p["levels"][i]["options"]) >= pr.max_opciones(self._p, i):
            return

        def poner(q):
            nueva = {"id": pr.id_temporal(q), "label": ""}
            if i == 0:
                nueva["role"] = "attack"
            q["levels"][i]["options"].append(nueva)
            if (q.get("points") or {}).get("level") == q["levels"][i]["id"]:
                q["points"]["values"][nueva["id"]] = 0
        self._cambiar(poner)
        self._pintar()
        fila = len(self._p["levels"][i]["options"]) - 1
        self._tabla.setCurrentCell(fila, 0)
        self._tabla.setFocus()
        self._tabla.editItem(self._tabla.item(fila, 0))

    def _borrar_opcion(self) -> None:
        if not self._p["levels"]:
            return
        i = self._nivel
        fila = self._tabla.currentRow()
        opciones = self._p["levels"][i]["options"]
        if not 0 <= fila < len(opciones):
            return

        def quitar(q):
            fuera = q["levels"][i]["options"].pop(fila)
            for n in q["levels"]:
                cuando = n.get("when")
                if cuando and cuando["level"] == q["levels"][i]["id"]:
                    cuando["options"] = [x for x in cuando["options"] if x != fuera["id"]]
            if q.get("points"):
                q["points"]["values"].pop(fuera["id"], None)
        self._cambiar(quitar)
        self._pintar()

    def _mover_opcion(self, paso: int) -> None:
        if not self._p["levels"]:
            return
        i = self._nivel
        fila = self._tabla.currentRow()
        destino = fila + paso
        opciones = self._p["levels"][i]["options"]
        if not (0 <= fila < len(opciones) and 0 <= destino < len(opciones)):
            return

        def mover(q):
            lista = q["levels"][i]["options"]
            lista[fila], lista[destino] = lista[destino], lista[fila]
        self._cambiar(mover)
        self._pintar()
        self._tabla.setCurrentCell(destino, 0)

    def deshacer(self) -> None:
        self._pila.undo()

    def rehacer(self) -> None:
        self._pila.redo()

    def _guardar_y_cerrar(self) -> None:
        if self._validar():
            return
        try:
            self.guardado = almacen.guardar(self._p)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, _t("studio.protocolo"), str(exc))
            return
        self._pila.setClean()
        self.accept()

    def reject(self) -> None:
        cambiado = pr.normalizar(self._p) != pr.normalizar(self._origen)
        if cambiado and self.guardado is None:
            respuesta = QMessageBox.question(
                self, _t("studio.descartar_titulo"), _t("studio.descartar_pregunta"),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if respuesta != QMessageBox.Yes:
                return
        super().reject()


class DialogoProtocolos(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        from karlos_core import identidad
        from karlos_core.views.animaciones import aparecer
        aparecer(self)
        self.setObjectName("pasoStudio")
        self.elegido: Optional[dict] = None
        self._protocolos: list[dict] = []
        self._i18n = I18n()
        self.setWindowTitle(identidad.en_marcha().nombre)
        self.setModal(True)
        self.setFixedSize(*ic.tamano())
        self._construir()
        ordenar_tab(self)
        self._traducir()
        self.refrescar()

    def exec(self):
        marco = getattr(self, "_marco", None)
        return marco.ejecutar(self) if marco is not None else super().exec()

    def _construir(self) -> None:
        p = Palette()
        c = colores_interfaz()
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(p.space_32, p.space_24, p.space_32, p.space_24)
        raiz.setSpacing(p.medida_0)
        cab = ic.Cabecera(c, self._i18n)
        self._linea = cab.linea
        self._idioma = cab.idioma
        self._idioma.currentIndexChanged.connect(self._cambiar_idioma)
        raiz.addLayout(cab.layout)
        raiz.addSpacing(p.space_24)
        self._titulo = QLabel("Studio")
        self._titulo.setObjectName("tituloStudio")
        raiz.addWidget(self._titulo)
        raiz.addSpacing(p.space_16)

        cuerpo = QHBoxLayout()
        cuerpo.setSpacing(p.space_16)
        pila = QVBoxLayout()
        pila.setSpacing(p.space_8)
        self._lista = QListWidget()
        self._lista.setObjectName("listaStudio")
        self._lista.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._lista.currentRowChanged.connect(lambda _f: self._habilitar())
        self._lista.itemDoubleClicked.connect(lambda _i: self._usar())
        pila.addWidget(self._lista, 1)
        self._vacio = QLabel()
        self._vacio.setObjectName("notaStudio")
        pila.addWidget(self._vacio)
        cuerpo.addLayout(pila, 1)

        acciones = QVBoxLayout()
        acciones.setSpacing(p.space_4)
        self._botones: dict[str, QWidget] = {}
        for clave, accion, atajo in (("studio.nuevo", self._nuevo, "Ctrl+N"),
                                     ("studio.ejemplo", self._ejemplo, ""),
                                     ("studio.editar", self._editar, "F2"),
                                     ("studio.duplicar", self._duplicar, "Ctrl+D"),
                                     ("studio.importar", self._importar, "Ctrl+I"),
                                     ("studio.exportar", self._exportar, "Ctrl+E"),
                                     ("studio.borrar", self._borrar, "Delete")):
            control = _boton("", "secundario")
            control.setMinimumWidth(132)
            control.clicked.connect(accion)
            if atajo:
                control.setToolTip(QKeySequence(atajo).toString(QKeySequence.NativeText))
                QShortcut(QKeySequence(atajo), self).activated.connect(accion)
            acciones.addWidget(control)
            self._botones[clave] = control
        acciones.addStretch(1)
        cuerpo.addLayout(acciones)
        raiz.addLayout(cuerpo, 1)
        raiz.addSpacing(p.space_16)

        pie = QHBoxLayout()
        pie.setSpacing(p.space_8)
        pie.addStretch(1)
        self._volver = ic.boton_fantasma("", c)
        self._volver.setMinimumHeight(ALTO_MINIMO)
        self._volver.clicked.connect(self.reject)
        pie.addWidget(self._volver)
        self._usar_b = ic.boton_primario("", c)
        self._usar_b.setMinimumHeight(ALTO_MINIMO)
        self._usar_b.setDefault(False)
        self._usar_b.setAutoDefault(False)
        self._usar_b.clicked.connect(self._usar)
        pie.addWidget(self._usar_b)
        raiz.addLayout(pie)

    def _traducir(self) -> None:
        t = self._i18n.t
        self._linea.setText(ic.linea_de_marca(self._i18n))
        for clave, control in self._botones.items():
            control.setText(t(clave))
        self._volver.setText(t("analisis.voltar"))
        self._usar_b.setText(t("studio.usar"))
        self._vacio.setText(t("studio.vacio"))
        self.refrescar()

    def _cambiar_idioma(self) -> None:
        codigo = self._idioma.currentData()
        if codigo and codigo != self._i18n.lang:
            self._i18n.set_lang(codigo)
            self._traducir()

    def _seleccionado(self) -> Optional[dict]:
        fila = self._lista.currentRow()
        return self._protocolos[fila] if 0 <= fila < len(self._protocolos) else None

    def seleccionar(self, protocolo_id: str) -> None:
        for fila, p in enumerate(self._protocolos):
            if p["id"] == protocolo_id:
                self._lista.setCurrentRow(fila)
                return

    def refrescar(self, elegir: str = "") -> None:
        actual = elegir or (self._seleccionado() or {}).get("id", "")
        self._protocolos = almacen.listar()
        self._lista.blockSignals(True)
        self._lista.clear()
        for p in self._protocolos:
            resumen = _t("studio.resumen", niveles=str(len(p["levels"])),
                         asaltos=str(p["rounds"]["count"]),
                         duracion=str(p["rounds"]["duration_s"]))
            if almacen.esta_usado(p):
                resumen += f" · {_t('studio.con_registros')}"
            item = QListWidgetItem(f"{p['name']}   {_t('studio.version', n=str(p['version']))}\n{resumen}")
            item.setToolTip(p.get("fingerprint", ""))
            self._lista.addItem(item)
        self._lista.blockSignals(False)
        self._vacio.setVisible(not self._protocolos)
        if self._protocolos:
            self._lista.setCurrentRow(0)
            self.seleccionar(actual)
        self._habilitar()

    def _habilitar(self) -> None:
        hay = self._seleccionado() is not None
        for clave in ("studio.editar", "studio.duplicar", "studio.exportar", "studio.borrar"):
            self._botones[clave].setEnabled(hay)
        self._usar_b.setEnabled(hay)

    def _abrir_editor(self, protocolo: Optional[dict]) -> Optional[dict]:
        editor = EditorProtocolo(protocolo, self)
        if editor.exec() and editor.guardado is not None:
            self.refrescar(editor.guardado["id"])
            return editor.guardado
        return None

    def _nuevo(self) -> None:
        self._abrir_editor(pr.nuevo())

    def _ejemplo(self) -> None:
        p = pr.ejemplo()
        p["id"] = ""
        self._abrir_editor(p)

    def _editar(self) -> None:
        p = self._seleccionado()
        if p is not None:
            self._abrir_editor(p)

    def _duplicar(self) -> None:
        p = self._seleccionado()
        if p is None:
            return
        copia = almacen.duplicar(p, _t("studio.copia", nombre=p["name"]))
        self.refrescar(copia["id"])

    def _importar(self) -> None:
        ruta, _ = QFileDialog.getOpenFileName(self, _t("studio.importar"), "", _t("studio.filtro"))
        if not ruta:
            return
        try:
            p = almacen.importar(Path(ruta))
        except (OSError, ValueError, RecursionError):
            QMessageBox.warning(self, _t("studio.importar"), _t("studio.no_valido"))
            return
        self.refrescar(p["id"])

    def _exportar(self) -> None:
        p = self._seleccionado()
        if p is None:
            return
        nombre = f"{pr.slug(p['name'])}-v{p['version']}.json"
        ruta, _ = QFileDialog.getSaveFileName(self, _t("studio.exportar"), nombre, _t("studio.filtro"))
        if ruta:
            almacen.exportar(p, Path(ruta))

    def _borrar(self) -> None:
        p = self._seleccionado()
        if p is None:
            return
        respuesta = QMessageBox.question(
            self, _t("studio.borrar_titulo"), _t("studio.borrar_pregunta", nombre=p["name"]),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if respuesta != QMessageBox.Yes:
            return
        almacen.borrar(p["id"])
        self.refrescar()

    def _usar(self) -> None:
        p = self._seleccionado()
        if p is None:
            return
        self.elegido = p
        self.accept()

    def keyPressEvent(self, evento) -> None:
        if evento.key() in (Qt.Key_Return, Qt.Key_Enter) and self._seleccionado() is not None:
            self._usar()
            return
        super().keyPressEvent(evento)
