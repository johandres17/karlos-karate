from __future__ import annotations

from karlos_core.views.componentes import apariencia

from karlos_core.views.theme import Palette, Typography

from typing import Optional, Sequence

from PySide6.QtCore import QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QMenu, QStyle,
                               QStyledItemDelegate, QVBoxLayout, QWidget)

from karlos_core.models.technique import AppColors


def _rotulo_de_fase(estado: str) -> str:
    from karlos_core.tiempo_movimiento import rotulo_de_fase
    return rotulo_de_fase(estado)
from karlos_core.utils.i18n import I18n

DATOS = Qt.UserRole + 1

ALTO_FILA = 36
BARRA = 2
MARGEN = 8

CATEGORIA = {"ATTACK": "ATAQUE", "DEFENSE": "DEFESA", "TACTICS": "TÁCTICA",
             "REFEREE STOP": "ÁRBITRO", "PENALTY": "PENALIZAÇÃO", "PHASE": "FASE"}
COLOR_FASE = {"fighting": f"{Palette().accent}", "non_fighting": f"{Palette().text_tertiary}", "stoppage": f"{Palette().border_hover}"}

def _categoria(cat: str) -> str:
    from karlos_core.utils.i18n import I18n
    if not cat:
        return ""
    clave = "log.cat." + cat.lower().replace(" ", "_")
    texto = I18n().t(clave)
    return texto if texto != clave else CATEGORIA.get(cat, cat.title())


PUNTUACION = {"IPPON": "IPPON", "WAZA": "WAZA-ARI", "WAZA-ARI": "WAZA-ARI",
              "YUKO": "YUKO"}


class _Pintor(QStyledItemDelegate):
    def __init__(self, colors: AppColors, parent=None) -> None:
        super().__init__(parent)
        self._c = colors
        p = Palette()
        self._tiempo = Typography.numerica()
        self._tiempo.setPointSizeF(p.size_ruler * 72 / 96)
        self._titulo = Typography.interfaz()
        self._titulo.setPixelSize(12)
        self._titulo.setWeight(QFont.Medium)
        self._meta = Typography.numerica()
        self._meta.setPixelSize(11)
        self._texto = QPen(QColor(p.text_primary))
        self._secundario = QPen(QColor(p.text_secondary))
        self._terciario = QPen(QColor(p.text_tertiary))
        self._seleccion = QColor(p.accent)

    def sizeHint(self, option, index) -> QSize:
        return QSize(0, ALTO_FILA)

    def _color_marca(self, score: str) -> Optional[str]:
        c = self._c
        return {"IPPON": c.green, "WAZA": c.accent, "WAZA-ARI": c.accent,
                "YUKO": c.yellow, "FOUL": c.aka}.get(score.upper())

    def paint(self, p: QPainter, option, index) -> None:
        d = index.data(DATOS) or {}
        c = self._c
        r = option.rect
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        hover = bool(option.state & QStyle.State_MouseOver)
        seleccion = bool(option.state & QStyle.State_Selected)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(Palette().accent_soft if seleccion else Palette().surface_2 if hover else Palette().bg_root))
        p.drawRoundedRect(QRectF(r), 8, 8)
        color_at = COLOR_FASE.get(d.get('fase', ''), None) or (
            c.aka if d.get('athlete') == 'AKA' else (
                c.ao if d.get('athlete') == 'AO' else c.muted))
        p.fillRect(QRect(r.left(), r.top() + 1, BARRA, r.height() - 2), QColor(color_at))
        if seleccion:
            p.fillRect(QRect(r.right() - 1, r.top() + 4, 2, r.height() - 8), self._seleccion)
        x = r.left() + BARRA + MARGEN
        ancho = max(20, r.width() - (x - r.left()) - MARGEN - (64 if hover else 0))
        p.setFont(self._tiempo)
        p.setPen(self._secundario)
        p.drawText(QRect(x, r.top() + 2, 42, 16), Qt.AlignVCenter, d.get('reloj', ''))
        p.setFont(self._titulo)
        p.setPen(self._texto)
        titulo = p.fontMetrics().elidedText(d.get('technique') or '—', Qt.ElideRight, max(20, ancho - 48))
        p.drawText(QRect(x + 48, r.top() + 2, max(20, ancho - 48), 16), Qt.AlignVCenter, titulo)
        p.setFont(self._meta)
        p.setPen(self._terciario)
        partes = [str(d.get('orden', '')), d.get('categoria', ''), d.get('level', ''), d.get('dur', '')]
        if d.get('score') and d['score'].upper() not in ('NONE', 'NO SCORE'):
            puntuacion = d['score'].upper()
            partes.append(_categoria("FOUL") if puntuacion == "FOUL"
                          else PUNTUACION.get(puntuacion, d['score']))
        pie = p.fontMetrics().elidedText('  ·  '.join(v for v in partes if v), Qt.ElideRight, ancho)
        p.drawText(QRect(x, r.top() + 18, ancho, 15), Qt.AlignVCenter, pie)
        p.restore()


class LogCompacto(QWidget):
    fila_pedida = Signal(int)
    editar_pedida = Signal(int)
    borrar_pedida = Signal(int)
    tabla_pedida = Signal()
    limpiar_pedida = Signal()

    def __init__(self, colors: AppColors, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._sin_duracion = False
        self._c = colors
        self._build()

    def _build(self) -> None:
        c = self._c
        self.setAutoFillBackground(True)
        apariencia(self, 'log_compacto_44')
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 8, 16, 8)
        lay.setSpacing(Palette().space_4)

        cab = QHBoxLayout()
        cab.setContentsMargins(Palette().medida_2, Palette().medida_0, Palette().medida_2, Palette().medida_0)
        from karlos_core.utils.i18n import I18n
        titulo = QLabel(I18n().t("log.titulo"))
        self._titulo = titulo
        apariencia(titulo, 'log_compacto_45')
        self._cuenta = QLabel("")
        self._cuenta.setFont(Typography.numerica())
        self._cuenta.setAlignment(Qt.AlignRight)
        apariencia(self._cuenta, 'log_compacto_46')
        cab.addWidget(titulo)
        cab.addStretch(1)
        cab.addWidget(self._cuenta)
        lay.addLayout(cab)

        self._lista = QListWidget()
        self._lista.setFont(Typography.numerica())
        self._lista.setItemDelegate(_Pintor(c, self._lista))
        self._lista.setSelectionMode(QAbstractItemView.SingleSelection)
        self._lista.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._lista.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._lista.setUniformItemSizes(True)
        self._lista.setMouseTracking(True)
        self._lista.itemEntered.connect(self._mostrar_acciones)
        self._lista.viewport().installEventFilter(self)
        from PySide6.QtWidgets import QPushButton
        import qtawesome as qta
        self._acciones_fila = []
        for icono, clave, senal in (('ph.pencil-simple', 'log.editar', self.editar_pedida),
                                    ('ph.trash', 'log.excluir', self.borrar_pedida)):
            boton = QPushButton(self._lista.viewport())
            boton.setFixedSize(28, 28)
            boton.setFocusPolicy(Qt.StrongFocus)
            boton.setIcon(qta.icon(icono, color=Palette().text_secondary))
            boton.setIconSize(QSize(16, 16))
            boton.setToolTip(I18n().t(clave))
            apariencia(boton, 'log_compacto_49')
            boton.clicked.connect(lambda _=False, s=senal: self._accion_fila(s))
            boton.hide()
            self._acciones_fila.append(boton)
        self._lista.setSpacing(Palette().medida_0)
        apariencia(self._lista, 'log_compacto_47')
        self._lista.itemClicked.connect(self._al_pulsar)
        self._lista.itemDoubleClicked.connect(self._al_doble_pulsar)
        self._lista.setContextMenuPolicy(Qt.CustomContextMenu)
        self._lista.customContextMenuRequested.connect(self._menu)
        lay.addWidget(self._lista, stretch=1)

    def _mostrar_acciones(self, item):
        self._item_hover = item
        caja = self._lista.visualItemRect(item)
        for i, boton in enumerate(self._acciones_fila):
            boton.move(caja.right() - 59 + i * 32, caja.top() + 4)
            boton.show()
            boton.raise_()

    def _accion_fila(self, senal):
        item = getattr(self, '_item_hover', None)
        if item is not None:
            indice = item.data(Qt.UserRole)
            for boton in self._acciones_fila:
                boton.hide()
            senal.emit(int(indice))

    def eventFilter(self, objeto, evento):
        from PySide6.QtCore import QEvent
        if objeto is self._lista.viewport() and evento.type() in (QEvent.Leave, QEvent.Wheel):
            from PySide6.QtGui import QCursor
            punto = self._lista.viewport().mapFromGlobal(QCursor.pos())
            if evento.type() == QEvent.Wheel or not self._lista.viewport().rect().contains(punto):
                for boton in self._acciones_fila:
                    boton.hide()
        return super().eventFilter(objeto, evento)

    def set_registros(self, registros: Sequence, fps: float,
                      solo_atleta: Optional[str] = None) -> None:
        actualizando = self._lista.updatesEnabled()
        self._lista.setUpdatesEnabled(False)
        try:
            self._poner_registros(registros, fps, solo_atleta)
        finally:
            self._lista.setUpdatesEnabled(actualizando)

    def _poner_registros(self, registros: Sequence, fps: float,
                         solo_atleta: Optional[str]) -> None:
        from karlos_core.utils.i18n import I18n as _I18n
        from karlos_core import catalogo as _cat
        self._titulo.setText(_I18n().t("log.titulo") + (f"  ·  {_cat.etiqueta(solo_atleta)}"
                                                         if solo_atleta else ""))
        self._lista.clear()
        self._item_hover = None
        for boton in self._acciones_fila:
            boton.hide()
        fps = fps if fps and fps > 0 else 30.0
        aka = ao = 0
        reparto: dict[str, int] = {}
        filas = []
        for i, r in enumerate(registros):
            atleta = getattr(r, "athlete", "") or ""
            if atleta == "AKA":
                aka += 1
            elif atleta == "AO":
                ao += 1
            cat = getattr(r, "category", "") or ""
            reparto[cat] = reparto.get(cat, 0) + 1
            if solo_atleta and atleta != solo_atleta:
                continue
            it = QListWidgetItem()
            it.setData(Qt.UserRole, i)
            it.setData(DATOS, self._datos(r, i, fps))
            filas.append(it)
        for item in reversed(filas):
            self._lista.addItem(item)
        from karlos_core import catalogo
        self._cuenta.setText(
            f"{len(registros)}   ·   {catalogo.etiqueta('AKA')} {aka}  "
            f"{catalogo.etiqueta('AO')} {ao}")
        self.setToolTip(self._resumen(reparto))

    def set_sin_duracion(self, activo: bool) -> None:
        self._sin_duracion = bool(activo)

    def _datos(self, r, i: int, fps: float) -> dict:
        seg = int(getattr(r, "f_start", 0) / fps)
        dur = getattr(r, "duration_s", 0.0) or 0.0
        cat = getattr(r, "category", "") or ""
        fase = (getattr(r, "technique", "") or "") if cat == "PHASE" else ""
        abierta = bool(fase) and int(getattr(r, "f_end", 0)) <= int(getattr(r, "f_start", 0))
        return {
            "orden": i + 1,
            "athlete": getattr(r, "athlete", "") or "",
            "technique": (_rotulo_de_fase(fase) if fase else getattr(r, "technique", "") or cat or "—"),
            "categoria": (f"{_categoria(cat)} · {__import__('karlos_core.catalogo', fromlist=['etiqueta']).etiqueta(getattr(r, 'athlete', ''))}"
                          if fase and getattr(r, "athlete", "") else _categoria(cat)),
            "level": getattr(r, "level", "") or "",
            "score": getattr(r, "score", "") or "",
            "reloj": f"{seg // 60:02d}:{seg % 60:02d}",
            "dur": (I18n().t("pro.em_curso") if abierta
                    else "" if (self._sin_duracion and not fase)
                    else (f"{dur:.1f}s" if dur else "")),
            "fase": fase,
        }

    @staticmethod
    def _resumen(reparto: dict) -> str:
        if not reparto:
            return I18n().t("log.vacio")
        orden = sorted(reparto.items(), key=lambda kv: -kv[1])
        return "\n".join(f"{_categoria(k) if k else '—'}: {v}" for k, v in orden)

    def _al_pulsar(self, item: QListWidgetItem) -> None:
        idx = item.data(Qt.UserRole)
        if idx is not None:
            self.fila_pedida.emit(int(idx))

    def _al_doble_pulsar(self, item: QListWidgetItem) -> None:
        idx = item.data(Qt.UserRole)
        if idx is not None:
            self.editar_pedida.emit(int(idx))

    def _menu(self, punto) -> None:
        if self._lista.count() == 0:
            return
        item = self._lista.itemAt(punto)
        idx = item.data(Qt.UserRole) if item is not None else None
        c = self._c
        menu = QMenu(self)
        apariencia(menu, 'log_compacto_48')
        ir = editar = borrar = None
        if idx is not None:
            ir = menu.addAction(I18n().t("log.ir_acao"))
            editar = menu.addAction(I18n().t("log.editar"))
            borrar = menu.addAction(I18n().t("log.excluir"))
            menu.addSeparator()
        tabla = menu.addAction(I18n().t("log.tabela"))
        menu.addSeparator()
        limpiar = menu.addAction(I18n().t("hub.ctx_clear_annotations"))
        elegido = menu.exec(self._lista.mapToGlobal(punto))
        if elegido is None:
            return
        if elegido is limpiar:
            self.limpiar_pedida.emit()
        elif elegido is tabla:
            self.tabla_pedida.emit()
        elif elegido is ir:
            self.fila_pedida.emit(int(idx))
        elif elegido is editar:
            self.editar_pedida.emit(int(idx))
        elif elegido is borrar:
            self.borrar_pedida.emit(int(idx))
