"""Logo de Mendeleev dibujado con QPainter (sin archivos externos).

Un átomo estilizado: núcleo con brillo, tres órbitas y electrones que giran
según `phase` (0-1), así la misma función sirve para el ícono y la splash.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QRadialGradient

ORBIT_COLORS = ("#8b7cf6", "#26c6da", "#ec5f5a")


def paint_logo(p: QPainter, rect: QRectF, phase: float = 0.0, *, tile: bool = True) -> None:
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    side = min(rect.width(), rect.height())
    c = rect.center()
    if tile:
        bg = QRectF(c.x() - side / 2, c.y() - side / 2, side, side)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#161a22"))
        p.drawRoundedRect(bg, side * 0.22, side * 0.22)
    r = side * (0.36 if tile else 0.46)
    pen_w = max(1.0, side * 0.035)
    for i, col in enumerate(ORBIT_COLORS):
        p.save()
        p.translate(c)
        p.rotate(i * 60 + 15)
        pen = QPen(QColor(col), pen_w)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(0, 0), r, r * 0.38)
        # electrón sobre la órbita
        a = 2 * math.pi * (phase * (1 + i * 0.35) + i / 3)
        e = QPointF(r * math.cos(a), r * 0.38 * math.sin(a))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(col).lighter(130))
        p.drawEllipse(e, pen_w * 1.5, pen_w * 1.5)
        p.restore()
    g = QRadialGradient(c, side * 0.12)
    g.setColorAt(0, QColor("#ffffff"))
    g.setColorAt(0.45, QColor("#c9c1ff"))
    g.setColorAt(1, QColor(139, 124, 246, 0))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawEllipse(c, side * 0.12, side * 0.12)
    p.restore()


def make_icon() -> QIcon:
    icon = QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        pm = QPixmap(s, s)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        paint_logo(p, QRectF(0, 0, s, s), 0.1)
        p.end()
        icon.addPixmap(pm)
    return icon
