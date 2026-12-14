from __future__ import annotations

from karlos_core.views.componentes import apariencia, clase

from karlos_core.views.theme import Palette, Typography
from karlos_core.views.componentes import opcion

from typing import Any, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from karlos_core.models.technique import AppColors
from karlos_core.utils.i18n import I18n

def _estados() -> tuple[str, ...]:
    from karlos_core.tiempo_movimiento import estados_activos
    return estados_activos()


def _asaltos_del_deporte() -> int:
    from karlos_core import catalogo
    try:
        return int(catalogo.activo().reglamento.asaltos)
    except Exception:
        return 3


def _teclas() -> dict[str, str]:
    from karlos_core.tiempo_movimiento import teclas_de_fase
    return {e: d for d, e in teclas_de_fase().items()}


def _que_es(estado: str) -> str:
    return I18n().t(f"tm.que_{estado}")


def _nombre(estado: Optional[str]) -> str:
    if not estado:
        return ""
    from karlos_core.tiempo_movimiento import rotulo_de_fase
    return rotulo_de_fase(estado)


def _reloj(frames: int, fps: float) -> str:
    s = max(0, frames) / max(float(fps), 1.0)
    return f"{int(s // 60)}:{s % 60:04.1f}"


def _reloj_absoluto(frame: int, fps: float) -> str:
    s = max(0, frame) / max(float(fps), 1.0)
    return f"{int(s // 60)}:{int(s % 60):02d}"


class PanelFases(QWidget):
    fase_pedida = Signal(str)
    quitar_pedido = Signal()
    ir_a = Signal(int)
    numero_de_asaltos = Signal(int)
    asalto_pulsado = Signal(int)
    inicio_pedido = Signal()
    fin_pedido = Signal()
    borrar_asalto_pedido = Signal(int)

    def __init__(self, colors: AppColors, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._c = colors
        self._botones: dict[str, QPushButton] = {}
        self._build()

    def _build(self) -> None:
        c = self._c
        root = QVBoxLayout(self)
        root.setContentsMargins(Palette().space_16, Palette().space_16, Palette().space_16, Palette().space_16)
        root.setSpacing(Palette().space_8)

        cab = QHBoxLayout()
        cab.addStretch(1)
        self._asalto = QLabel("")
        self._asalto.setVisible(False)
        apariencia(self._asalto, 'panel_fases_63')
        cab.addWidget(self._asalto)
        root.addLayout(cab)

        self._numeros: dict[int, QPushButton] = {}
        if _asaltos_del_deporte() > 1:
            fila_n = QHBoxLayout()
            fila_n.setSpacing(Palette().space_4)
            etiqueta_n = QLabel(I18n().t("tm.asaltos_del_combate"))
            apariencia(etiqueta_n, 'panel_fases_69')
            fila_n.addWidget(etiqueta_n)
            for n in (1, 2, 3):
                b = QPushButton(str(n))
                b.setFixedSize(32, 28)
                b.setCursor(Qt.PointingHandCursor)
                b.setFocusPolicy(Qt.StrongFocus)
                b.clicked.connect(lambda _=False, k=n: self.numero_de_asaltos.emit(k))
                self._numeros[n] = b
                fila_n.addWidget(b)
            fila_n.addStretch(1)
            root.addLayout(fila_n)

        self._fila_asaltos = QHBoxLayout()
        self._fila_asaltos.setSpacing(Palette().space_8)
        self._pastillas: list[QPushButton] = []
        root.addLayout(self._fila_asaltos)

        fila_fg = QHBoxLayout()
        fila_fg.setSpacing(Palette().space_8)
        self._boton_f = QPushButton()
        self._boton_g = QPushButton()
        self._boton_borrar = QPushButton()
        for b, senal in ((self._boton_f, self.inicio_pedido), (self._boton_g, self.fin_pedido)):
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.StrongFocus)
            b.setMinimumHeight(28)
            b.clicked.connect(senal.emit)
            fila_fg.addWidget(b, 1)
        self._boton_borrar.setCursor(Qt.PointingHandCursor)
        self._boton_borrar.setFocusPolicy(Qt.StrongFocus)
        self._boton_borrar.setMinimumHeight(28)
        self._boton_borrar.clicked.connect(lambda: self.borrar_asalto_pedido.emit(self._elegido))
        fila_fg.addWidget(self._boton_borrar)
        root.addLayout(fila_fg)
        self._elegido = 0
        self._guia = QLabel("")
        self._guia.setVisible(False)
        self._guia.setWordWrap(True)
        apariencia(self._guia, 'panel_fases_64')
        root.addWidget(self._guia)

        self._tarjeta = QFrame()
        self._tarjeta.setObjectName("tarjetaFase")
        tl = QHBoxLayout(self._tarjeta)
        tl.setContentsMargins(0, Palette().space_16, 0, Palette().space_16)
        self._fase_grande = QLabel("—")
        apariencia(self._fase_grande, 'panel_fases_65')
        tl.addWidget(self._fase_grande, 1)
        self._crono = QLabel("0:00.0")
        self._crono.setFont(Typography.numerica())
        self._crono.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        apariencia(self._crono, 'panel_fases_66')
        tl.addWidget(self._crono)
        root.addWidget(self._tarjeta)

        teclas = _teclas()
        from karlos_core.views.animaciones import animar_control
        rejilla = QGridLayout()
        rejilla.setHorizontalSpacing(Palette().space_8)
        rejilla.setVerticalSpacing(Palette().space_8)
        rejilla.setColumnStretch(0, 1)
        rejilla.setColumnStretch(1, 1)
        for i, estado in enumerate(_estados()):
            b = opcion(_nombre(estado), teclas.get(estado, ""))
            b.setFocusPolicy(Qt.StrongFocus)
            b.setToolTip(_que_es(estado))
            animar_control(b)
            b.clicked.connect(lambda _=False, e=estado: self.fase_pedida.emit(e))
            self._botones[estado] = b
            rejilla.addWidget(b, i // 2, i % 2)
        root.addLayout(rejilla)
        root.addStretch(1)
        self._pintar_estado(None)

    def _pastilla(self, n: int) -> QPushButton:
        boton = QPushButton()
        boton.setMinimumHeight(28)
        boton.setCursor(Qt.PointingHandCursor)
        boton.setFocusPolicy(Qt.StrongFocus)
        boton.clicked.connect(lambda _=False, k=n: self.asalto_pulsado.emit(k))
        return boton

    def _estilo_boton(self, boton: QPushButton, activo: bool, color: str) -> None:
        c = self._c
        boton.setEnabled(activo)
        if activo:
            boton.setStyleSheet(f"QPushButton{{background:{c.panel};color:{c.text};"
                                f"border:{Palette().medida_1}px solid {color};border-radius:{Palette().radius_control}px;font-size:{Palette().size_meta}px;"
                                f"font-weight:600;padding:{Palette().medida_2}px {Palette().space_8}px;}}"
                                f"QPushButton:hover{{background:{c.border};}}")
        else:
            apariencia(boton, 'panel_fases_71')

    def _pintar_asaltos(self, asaltos: Any, frame: int, fps: float,
                        atleta: str = "", propios: bool = False, elegido: int = 0) -> None:
        c = self._c
        total = int(getattr(asaltos, "total", 0) or 0) if asaltos is not None else 0
        for n, b in self._numeros.items():
            marcado = n == total
            clase(b, 'clase', 'segmento')
            clase(b, 'seleccionado', marcado)
        while len(self._pastillas) < total:
            p = self._pastilla(len(self._pastillas) + 1)
            self._pastillas.append(p)
            self._fila_asaltos.addWidget(p)
        for i, p in enumerate(self._pastillas):
            p.setVisible(i < total)
        self._elegido = elegido if 1 <= elegido <= total else 0
        if total == 0:
            self._poner_guia("")
            for b in (self._boton_f, self._boton_g, self._boton_borrar):
                b.setVisible(False)
            return
        for b in (self._boton_f, self._boton_g):
            b.setVisible(True)
        abierto = next((n for n in range(1, total + 1)
                        if asaltos.inicio(n) is not None and asaltos.fin(n) is None), 0)
        siguiente = next((n for n in range(1, total + 1) if asaltos.inicio(n) is None), 0)
        for n in range(1, total + 1):
            p = self._pastillas[n - 1]
            p.setFont(Typography.numerica())
            ini, fin = asaltos.inicio(n), asaltos.fin(n)
            nombre = I18n().t("tm.asalto_corto", n=str(n))
            if ini is not None and fin is not None:
                p.setText(f"{nombre}  ✓ {_reloj(fin - ini + 1, fps)}")
                fondo, borde, color = Palette().surface_3, c.green, c.text
            elif ini is not None:
                p.setText(f"{nombre}  ● {_reloj(max(0, frame - ini + 1), fps)}")
                fondo, borde, color = Palette().surface_3, c.border, c.text
            else:
                p.setText(f"{nombre}  {I18n().t('tm.asalto_tecla_f')}")
                fondo, borde, color = "transparent", c.border, c.muted
            grosor = 1
            if n == self._elegido:
                borde = f"{Palette().text_primary}"
            p.setStyleSheet(f"QPushButton{{background:{fondo};border:{grosor}px solid {borde};"
                            f"border-radius:{Palette().radius_control}px;color:{color};font-size:{Palette().size_meta}px;font-weight:600;"
                            f"padding:{Palette().medida_3}px {Palette().space_8}px;}}")
        t = I18n().t
        if self._elegido:
            n = self._elegido
            self._boton_f.setText(t("tm.boton_mover_inicio", n=str(n)))
            self._boton_g.setText(t("tm.boton_mover_fin", n=str(n)))
            self._boton_borrar.setText(t("tm.boton_borrar", n=str(n)))
            self._estilo_boton(self._boton_f, True, c.accent)
            self._estilo_boton(self._boton_g, asaltos.inicio(n) is not None, c.accent)
            self._estilo_boton(self._boton_borrar, True, c.red if hasattr(c, "red") else f"{Palette().aka}")
            self._boton_borrar.setVisible(True)
            self._poner_guia(t("tm.guia_corrigiendo", n=str(n)))
            return
        self._boton_borrar.setVisible(False)
        self._boton_f.setText(t("tm.boton_abrir", n=str(siguiente) if siguiente and not abierto else "–"))
        self._boton_g.setText(t("tm.boton_cerrar", n=str(abierto) if abierto else "–"))
        self._estilo_boton(self._boton_f, bool(siguiente) and not abierto, c.green)
        self._estilo_boton(self._boton_g, bool(abierto), c.accent)
        if abierto:
            self._poner_guia(t("tm.guia_cerrar", n=str(abierto),
                                 desde=_reloj_absoluto(asaltos.inicio(abierto), fps)))
        elif siguiente:
            self._poner_guia(t("tm.guia_abrir", n=str(siguiente), total=str(total)))
        elif propios:
            from karlos_core import catalogo
            self._poner_guia(t("tm.guia_hechos_atleta", total=str(total),
                                 atleta=catalogo.etiqueta(atleta)))
        else:
            self._poner_guia(t("tm.guia_hechos", total=str(total)))

    def _poner_guia(self, texto: str) -> None:
        self._guia.setText(texto)
        self._guia.setVisible(bool(texto))

    def _pintar_estado(self, activo: Optional[str]) -> None:
        apariencia(self._tarjeta, 'panel_fases_68')
        self._fase_grande.setText(_nombre(activo) if activo else I18n().t("tm.sin_fase"))
        for estado, b in self._botones.items():
            clase(b, 'seleccionado', estado == activo)

    def actualizar(self, fases: Any, asaltos: Any, frame: int, fps: float,
                   atleta: str = "", asaltos_propios: bool = False, elegido: int = 0) -> None:
        activo = fases.estado_en(frame) if fases is not None else None
        self._pintar_estado(activo)
        self._pintar_asaltos(asaltos, frame, fps, atleta, asaltos_propios, elegido)
        if asaltos is not None:
            n = asaltos.de_fotograma(frame) or asaltos.en_curso
            self._asalto.setText(I18n().t("tm.asalto", n=str(n), total=str(asaltos.total)))
            self._asalto.setVisible(True)
        if fases is None or fases.vacias:
            self._crono.setText("0:00.0")
            return
        desde = max((f for f, _e in fases.marcas if f <= frame), default=None)
        self._crono.setText(_reloj(frame - desde + 1, fps) if desde is not None else "0:00.0")
