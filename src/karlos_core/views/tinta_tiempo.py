from __future__ import annotations

from karlos_core.views.theme import Palette, Typography
from karlos_core.views.componentes import color_qt

class TintaTiempo:
    def __init__(self):
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QPen
        p = Palette()
        self.fuente = Typography.numerica()
        self.fuente.setPixelSize(11)
        self.etiqueta = Typography.interfaz()
        self.etiqueta.setPixelSize(11)
        self.etiqueta.setWeight(QFont.Medium)
        self.metricas = QFontMetrics(self.etiqueta)
        self.radio = p.clip_radius
        colores = dict(cama=p.bg_root, mayor=p.border_default, menor=p.border_default,
                       texto=p.text_tertiary, principal=p.text_primary, secundario=p.text_secondary,
                       acento=p.accent, ventana=p.zoom_window, pendiente=p.pending_span,
                       aka=p.aka, ao=p.ao, neutro=p.surface_3, parada=p.border_hover,
                       pista=p.surface_3, inicio=p.text_tertiary, fin=p.text_tertiary)
        self.colores = {k: color_qt(v) for k, v in colores.items()}
        self.pinceles = {k: QBrush(v) for k, v in self.colores.items()}
        self.plumas = {k: QPen(v, 1) for k, v in self.colores.items()}
        self.discontinua = QPen(self.colores['texto'], 1, Qt.DashLine)
        self.seleccion = QPen(self.colores['acento'], 1.5)
        self.tirador = self.plumas['principal']
        self.rellenos = {}
        for clave in ('aka', 'ao', 'neutro'):
            color = QColor(self.colores[clave])
            color.setAlphaF(0.85 if clave != 'neutro' else 1.0)
            self.rellenos[clave] = QBrush(color)
        for clave in ('aka', 'ao'):
            color = QColor(self.colores[clave])
            color.setAlphaF(0.3)
            self.rellenos[clave + '_suave'] = QBrush(color)

    def clip(self, pintor, caja, clave, texto='', puntual=False, seleccionado=False, izquierda=0, derecha=None):
        from PySide6.QtCore import QPointF, QRectF, Qt
        pintor.setPen(Qt.NoPen)
        pintor.setBrush(self.rellenos[clave])
        if puntual:
            pintor.drawEllipse(QPointF(caja.left(), caja.center().y()), 3, 3)
            return
        pintor.drawRoundedRect(caja, self.radio, self.radio)
        if seleccionado:
            pintor.setPen(self.seleccion)
            pintor.setBrush(Qt.NoBrush)
            pintor.drawRoundedRect(caja.adjusted(0.75, 0.75, -0.75, -0.75), self.radio, self.radio)
        if caja.width() >= Palette().clip_label_min and caja.height() >= 14 and texto:
            pintor.setFont(self.etiqueta)
            pintor.setPen(self.plumas['secundario' if clave == 'neutro' else 'principal'])
            caja_texto = QRectF(caja)
            caja_texto.setLeft(max(izquierda, caja.left()) + 7)
            caja_texto.setRight(min(caja.right(), derecha if derecha is not None else pintor.device().width()) - 4)
            texto = self.metricas.elidedText(texto, Qt.ElideRight, max(0, int(caja_texto.width())))
            pintor.drawText(caja_texto, Qt.AlignVCenter | Qt.AlignLeft, texto)

    def cursor(self, pintor, x, alto, cap=False):
        from PySide6.QtCore import QPointF
        pintor.setPen(self.plumas['principal'])
        pintor.drawLine(QPointF(x, 0), QPointF(x, alto))

    def regla(self, pintor, ancho, a, b, fps, x_de):
        from PySide6.QtCore import QPointF, QRectF, Qt
        alto = Palette().scale_height
        pintor.setFont(self.fuente)
        duracion = (b - a) / max(1, fps)
        paso_s = next((v for v in (0.5, 1, 2, 5, 10, 30, 60, 120, 300) if ancho * v / max(0.001, duracion) >= 80), 600)
        import math
        menor_s = paso_s / 4
        primero = max(0, math.floor(a / max(1, fps) / menor_s))
        ultimo = math.ceil(b / max(1, fps) / menor_s)
        for i in range(primero, ultimo + 1):
            seg = i * menor_s
            x = x_de(seg * fps)
            pintor.setPen(self.plumas['mayor'])
            pintor.drawLine(QPointF(x, alto), QPointF(x, alto - 4))
            if i % 4 == 0 and 0 <= x <= ancho - 40:
                texto = f'{int(seg) // 60}:{int(seg) % 60:02d}' if seg >= 60 else f'{seg:g}s'
                pintor.setPen(self.plumas['texto'])
                pintor.drawText(QRectF(x + 5, 0, 58, 12), Qt.AlignLeft | Qt.AlignVCenter, texto)
