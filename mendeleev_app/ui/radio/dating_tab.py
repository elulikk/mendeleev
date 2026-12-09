"""Pestaña Datación: radiocarbono (C-14) y uranio–plomo."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QDoubleSpinBox, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QSlider, QVBoxLayout, QWidget,
)

from ...core import decay as dk
from ...core import repository as repo
from .. import theme as th
from .common import SERIES, STABLE, plain_spin, ui_font

Y = dk.YEAR


class DatingCurve(QWidget):
    """Padre que baja y producto que sube; una marca en la edad de la muestra. Clic = elegir edad."""

    agePicked = Signal(float)

    def __init__(self, half_life: float, t_max: float, parent_name: str, child_name: str,
                 unit: float, unit_label: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(200)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setCursor(Qt.CrossCursor)
        self.hl, self.t_max = half_life, t_max
        self.parent_name, self.child_name = parent_name, child_name
        self.unit, self.unit_label = unit, unit_label
        self.age = 0.0

    def set_age(self, age: float) -> None:
        self.age = age
        self.update()

    def _rect(self) -> QRectF:
        return QRectF(46, 12, self.width() - 70, self.height() - 52)

    def mousePressEvent(self, ev) -> None:
        self._pick(ev.position().x())

    def mouseMoveEvent(self, ev) -> None:
        if ev.buttons() & Qt.LeftButton:
            self._pick(ev.position().x())

    def _pick(self, x: float) -> None:
        r = self._rect()
        f = min(1.0, max(0.0, (x - r.left()) / r.width()))
        self.agePicked.emit(f * self.t_max)

    def paintEvent(self, ev) -> None:
        t = th.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self._rect()
        p.setPen(QPen(QColor(t.border), 1))
        p.setBrush(QColor(t.surface_alt))
        p.drawRoundedRect(r.adjusted(-2, -2, 2, 2), 6, 6)
        p.setFont(ui_font(8.5))
        lam = dk.decay_constant(self.hl)
        # vidas medias
        k = 1
        while k * self.hl <= self.t_max:
            x = r.left() + k * self.hl / self.t_max * r.width()
            p.setPen(QPen(QColor(t.border), 1, Qt.DotLine))
            p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
            p.setPen(QColor(t.text_muted))
            p.drawText(QRectF(x - 60, r.bottom() + 4, 120, 14), Qt.AlignHCenter,
                       f"{repo.format_number(k * self.hl / self.unit, 0 if self.hl / self.unit >= 100 else 2)}")
            k += 1
        p.setPen(QColor(t.text_faint))
        p.drawText(QRectF(r.left(), r.bottom() + 20, r.width(), 14), Qt.AlignHCenter,
                   f"{self.unit_label} · las líneas punteadas son vidas medias")
        for v in (0, 0.25, 0.5, 0.75, 1):
            y = r.bottom() - v * r.height()
            p.setPen(QColor(t.text_muted))
            p.drawText(QRectF(0, y - 8, r.left() - 6, 16), Qt.AlignRight | Qt.AlignVCenter, f"{round(v * 100)} %")
        for col, fn, name in ((QColor(SERIES[0]), lambda tt: math.exp(-lam * tt), self.parent_name),
                              (QColor(STABLE), lambda tt: 1 - math.exp(-lam * tt), self.child_name)):
            path = QPainterPath()
            for i in range(201):
                tt = self.t_max * i / 200
                pt = QPointF(r.left() + i / 200 * r.width(), r.bottom() - fn(tt) * r.height())
                path.moveTo(pt) if i == 0 else path.lineTo(pt)
            p.setPen(QPen(col, 2.4))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
        # leyenda
        p.setFont(ui_font(9, True))
        for i, (col, name) in enumerate(((QColor(SERIES[0]), self.parent_name), (QColor(STABLE), self.child_name))):
            p.setPen(col)
            p.drawText(QRectF(r.right() - 220, r.top() + 4 + i * 18, 212, 16), Qt.AlignRight, name)
        # edad
        if self.age > 0:
            x = r.left() + min(1.0, self.age / self.t_max) * r.width()
            y = r.bottom() - math.exp(-lam * self.age) * r.height()
            p.setPen(QPen(QColor(t.accent), 2))
            p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
            p.setBrush(QColor(t.accent))
            p.drawEllipse(QPointF(x, y), 5, 5)
        p.end()


def _panel(title: str) -> tuple[QFrame, QVBoxLayout]:
    f = QFrame()
    f.setObjectName("RadioPanel")
    lay = QVBoxLayout(f)
    lay.setContentsMargins(14, 10, 14, 12)
    lay.setSpacing(6)
    cap = QLabel(title)
    cap.setObjectName("RadioCaption")
    lay.addWidget(cap)
    return f, lay


class DatingTab(QWidget):
    C14_EXAMPLES = (("Pergamino medieval", 700), ("Tumba egipcia", 4500), ("Pinturas de Lascaux", 17000),
                    ("Límite del método", 50000))
    UPB_EXAMPLES = (("Granito de 1.000 M años", 1.0e9), ("Rocas lunares", 4.46e9),
                    ("Zircón de Jack Hills", 4.4e9), ("Meteoritos (edad del sistema solar)", 4.567e9))

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from .decay_tab import th_locale

        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)

        # ---- carbono-14
        box, lay = _panel("CARBONO-14 (RADIOCARBONO)")
        txt = QLabel("Mientras un ser vive, incorpora carbono del aire con la misma proporción de C-14 que la "
                     "atmósfera. Cuando muere deja de reponerlo y el C-14 decae (β⁻ → N-14) con una vida media de "
                     "5.730 años. Midiendo cuánto C-14 queda respecto de un ser vivo, se sabe cuándo murió. "
                     "Sirve hasta unos 50.000 años.")
        txt.setWordWrap(True)
        txt.setObjectName("Muted")
        lay.addWidget(txt)
        row = QHBoxLayout()
        lbl = QLabel("C-14 que queda")
        row.addWidget(lbl)
        self.c14 = QDoubleSpinBox()
        self.c14.setLocale(th_locale())
        self.c14.setRange(0.1, 100)
        self.c14.setDecimals(1)
        self.c14.setSuffix(" %")
        self.c14.setValue(50)
        plain_spin(self.c14)
        self.c14.valueChanged.connect(self._c14_changed)
        row.addWidget(self.c14)
        self.c14_slider = QSlider(Qt.Horizontal)
        self.c14_slider.setRange(1, 1000)
        self.c14_slider.setValue(500)
        self.c14_slider.valueChanged.connect(lambda v: self.c14.setValue(v / 10))
        row.addWidget(self.c14_slider, 1)
        lay.addLayout(row)
        self.c14_age = QLabel()
        self.c14_age.setObjectName("RadioBig")
        lay.addWidget(self.c14_age)
        ex = QHBoxLayout()
        for name, years in self.C14_EXAMPLES:
            b = QPushButton(name)
            b.setToolTip(f"≈ {repo.format_number(years, 0)} años")
            b.clicked.connect(lambda _c=False, yy=years: self._set_c14_age(yy * Y))
            ex.addWidget(b)
        lay.addLayout(ex)
        self.c14_curve = DatingCurve(dk.C14_HALF_LIFE, 6 * dk.C14_HALF_LIFE, "C-14", "N-14 (ya decayó)", Y, "años")
        self.c14_curve.agePicked.connect(self._set_c14_age)
        lay.addWidget(self.c14_curve, 1)
        root.addWidget(box, 1)

        # ---- uranio-plomo
        box, lay = _panel("URANIO–PLOMO")
        txt = QLabel("Al cristalizar, un zircón atrapa uranio pero rechaza el plomo. Con el tiempo el U-238 decae, "
                     "por una cadena de 14 pasos, hasta Pb-206 estable (vida media: 4.468 millones de años). "
                     "Midiendo cuánto plomo hay por cada átomo de uranio: edad = ln(1 + Pb/U) / λ. "
                     "Con él se fechó la Tierra en unos 4.540 millones de años.")
        txt.setWordWrap(True)
        txt.setObjectName("Muted")
        lay.addWidget(txt)
        row = QHBoxLayout()
        row.addWidget(QLabel("Pb-206 por cada U-238"))
        self.pbu = QDoubleSpinBox()
        self.pbu.setLocale(th_locale())
        self.pbu.setRange(0.0, 3.0)
        self.pbu.setDecimals(3)
        self.pbu.setSingleStep(0.01)
        self.pbu.setValue(1.0)
        plain_spin(self.pbu)
        self.pbu.valueChanged.connect(self._pbu_changed)
        row.addWidget(self.pbu)
        self.pbu_slider = QSlider(Qt.Horizontal)
        self.pbu_slider.setRange(0, 3000)
        self.pbu_slider.setValue(1000)
        self.pbu_slider.valueChanged.connect(lambda v: self.pbu.setValue(v / 1000))
        row.addWidget(self.pbu_slider, 1)
        lay.addLayout(row)
        self.pbu_age = QLabel()
        self.pbu_age.setObjectName("RadioBig")
        lay.addWidget(self.pbu_age)
        ex = QHBoxLayout()
        for name, years in self.UPB_EXAMPLES:
            b = QPushButton(name.split(" (")[0])
            b.setToolTip(f"{name}: ≈ {dk.format_duration(years * Y)}")
            b.clicked.connect(lambda _c=False, yy=years: self._set_pbu_age(yy * Y))
            ex.addWidget(b)
        lay.addLayout(ex)
        self.pbu_curve = DatingCurve(dk.U238_HALF_LIFE, 3 * dk.U238_HALF_LIFE, "U-238", "Pb-206", 1e9 * Y,
                                     "miles de millones de años")
        self.pbu_curve.agePicked.connect(self._set_pbu_age)
        lay.addWidget(self.pbu_curve, 1)
        root.addWidget(box, 1)

        self._c14_changed(self.c14.value())
        self._pbu_changed(self.pbu.value())

    # carbono
    def _set_c14_age(self, age: float) -> None:
        self.c14.setValue(max(0.1, 100 * math.exp(-dk.decay_constant(dk.C14_HALF_LIFE) * age)))

    def _c14_changed(self, v: float) -> None:
        self.c14_slider.blockSignals(True)
        self.c14_slider.setValue(round(v * 10))
        self.c14_slider.blockSignals(False)
        age = dk.carbon14_age(v / 100)
        self.c14_age.setText(f"Edad: {repo.format_number(round(age / Y, -1 if age > 1000 * Y else 0), 0)} años")
        self.c14_curve.set_age(age)

    # uranio-plomo
    def _set_pbu_age(self, age: float) -> None:
        self.pbu.setValue(min(3.0, dk.pb_per_u_at(age)))

    def _pbu_changed(self, v: float) -> None:
        self.pbu_slider.blockSignals(True)
        self.pbu_slider.setValue(round(v * 1000))
        self.pbu_slider.blockSignals(False)
        age = dk.uranium_lead_age(v)
        self.pbu_age.setText(f"Edad: {dk.format_duration(age)}" if age > 0 else "Edad: recién cristalizado")
        self.pbu_curve.set_age(age)
