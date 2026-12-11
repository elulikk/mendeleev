"""Pestaña Radiación: una fuente α/β/γ, blindajes y distancia; partículas que pasan o quedan frenadas."""
from __future__ import annotations

import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QScrollArea, QSizePolicy, QSlider,
    QVBoxLayout, QWidget,
)

from ...core import decay as dk
from ...core import repository as repo
from .. import theme as th
from .common import RAD_GLYPH, RAD_NAME, draw_trefoil, plain_spin, rad_color, ui_font

KINDS = ("alpha", "beta", "gamma")
SPEED = {"alpha": 260.0, "beta": 520.0, "gamma": 780.0}     # px/s en pantalla
SLOTS = 3
DEFAULT_LAYERS = (("papel", 0.1), ("aluminio", 5.0), ("plomo", 20.0))   # mm


class Particle:
    __slots__ = ("kind", "x", "y", "vy", "stop_x", "alive", "fade")

    def __init__(self, kind: str, y: float, vy: float, stop_x: float | None) -> None:
        self.kind, self.x, self.y, self.vy, self.stop_x = kind, 0.0, y, vy, stop_x
        self.alive = True
        self.fade = 1.0


class ShieldView(QWidget):
    """Fuente a la izquierda, capas en el medio y detector a la derecha."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(520, 300)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.kinds: dict[str, bool] = {k: True for k in KINDS}
        self.layers: list[tuple[str, float]] = []      # (material, espesor cm)
        self.distance = 10.0                              # cm de la fuente al detector
        self.parts: list[Particle] = []
        self.hits = {k: 0 for k in KINDS}
        self._rng = random.Random()
        self._last = time.monotonic()
        self._spawn_acc = 0.0
        self._timer = QTimer(self, interval=16, timeout=self._tick)

    def showEvent(self, ev) -> None:
        self._last = time.monotonic()
        self._timer.start()
        super().showEvent(ev)

    def hideEvent(self, ev) -> None:
        self._timer.stop()
        super().hideEvent(ev)

    def configure(self, kinds: dict[str, bool], layers: list[tuple[str, float]], distance: float) -> None:
        self.kinds, self.layers, self.distance = kinds, layers, distance
        self.parts.clear()
        self.hits = {k: 0 for k in KINDS}
        self.update()

    # geometría: fuente en x0, capas repartidas en el tramo, detector en x1
    def _geo(self):
        x0, x1 = 70.0, self.width() - 80.0
        n = len(self.layers)
        span = x1 - x0
        slabs = []
        if n:
            gap = span / (n + 1)
            for i, (key, cm) in enumerate(self.layers):
                w = max(6.0, min(gap * 0.6, 8 + 26 * math.log10(1 + cm * 10)))
                cx = x0 + gap * (i + 1)
                slabs.append((key, cm, cx - w / 2, w))
        return x0, x1, slabs

    def _det(self, x1: float, h: float) -> QRectF:
        """El detector se ve más chico cuanto más lejos está (ángulo sólido)."""
        dh = 24 + 150 * dk.inverse_square(self.distance, 10.0) ** 0.5
        return QRectF(x1, h / 2 - dh / 2, 30, dh)

    def _stop_point(self, kind: str) -> float | None:
        """Dónde se frena (x en pantalla) o None si llega al detector."""
        x0, x1, slabs = self._geo()
        for key, cm, sx, w in slabs:
            tr = dk.transmission(kind, dk.MATERIALS[key], cm)
            if self._rng.random() > tr:
                return sx + self._rng.random() * w
        air = dk.transmission(kind, dk.AIR, self.distance)
        if self._rng.random() > air:
            return x0 + (x1 - x0) * (0.2 + 0.8 * self._rng.random())
        return None

    def _tick(self) -> None:
        now = time.monotonic()
        dt = min(0.05, now - self._last)
        self._last = now
        on = [k for k in KINDS if self.kinds.get(k)]
        x0, x1, _ = self._geo()
        h = self.height()
        if on:
            self._spawn_acc += dt * 26
            while self._spawn_acc >= 1:
                self._spawn_acc -= 1
                k = self._rng.choice(on)
                # dispersión por geometría: menos partículas apuntan al detector si está lejos
                spread = min(1.0, 0.18 + 0.82 * (1 - dk.inverse_square(self.distance, 10.0)))
                vy = (self._rng.random() - 0.5) * 2 * spread * 0.45
                pt = Particle(k, h / 2 + (self._rng.random() - 0.5) * 10, vy, self._stop_point(k))
                pt.x = x0 + 14
                self.parts.append(pt)
        for pt in self.parts:
            if pt.alive:
                v = SPEED[pt.kind] * (x1 - x0) / 700
                pt.x += v * dt
                pt.y += pt.vy * v * dt
                if pt.stop_x is not None and pt.x >= pt.stop_x:
                    pt.x = pt.stop_x
                    pt.alive = False
                elif pt.x >= x1:
                    pt.alive = False
                    det = self._det(x1, h)
                    if det.contains(QPointF(pt.x + 1, pt.y)):
                        self.hits[pt.kind] += 1
                    pt.stop_x = None
                elif pt.y < 0 or pt.y > h:
                    pt.alive = False
            else:
                pt.fade -= dt * 1.6
        self.parts = [pt for pt in self.parts if pt.fade > 0][-600:]
        self.update()

    def paintEvent(self, ev) -> None:
        t = th.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.setPen(QPen(QColor(t.border), 1))
        p.setBrush(QColor(t.surface_alt))
        p.drawRoundedRect(QRectF(2, 2, w - 4, h - 4), 12, 12)
        x0, x1, slabs = self._geo()
        # capas
        p.setFont(ui_font(8.5))
        for key, cm, sx, sw in slabs:
            mat = dk.MATERIALS[key]
            col = QColor(mat.color)
            p.setPen(QPen(col.darker(140), 1))
            p.setBrush(col)
            p.drawRoundedRect(QRectF(sx, 30, sw, h - 70), 3, 3)
            p.setPen(QColor(t.text))
            p.drawText(QRectF(sx - 50, h - 38, sw + 100, 16), Qt.AlignHCenter, mat.name)
            p.setPen(QColor(t.text_muted))
            p.drawText(QRectF(sx - 50, h - 22, sw + 100, 16), Qt.AlignHCenter, _mm(cm))
        # fuente y detector
        draw_trefoil(p, QPointF(x0 - 22, h / 2), 20)
        p.setPen(QColor(t.text_muted))
        p.drawText(QRectF(x0 - 60, h / 2 + 26, 80, 16), Qt.AlignHCenter, "Fuente")
        det = self._det(x1, h)
        p.setPen(QPen(QColor(t.text_muted), 1.5))
        p.setBrush(QColor(t.surface))
        p.drawRoundedRect(det, 6, 6)
        p.setPen(QColor(t.text_muted))
        p.drawText(QRectF(x1 - 30, det.bottom() + 4, 90, 16), Qt.AlignHCenter, "Detector")
        p.drawText(QRectF(x0, 8, x1 - x0, 16), Qt.AlignHCenter, f"distancia: {_cm(self.distance)} de aire")
        # partículas
        for pt in self.parts:
            col = rad_color(pt.kind)
            col.setAlphaF(max(0.0, min(1.0, pt.fade)))
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            if pt.kind == "gamma":
                p.setPen(QPen(col, 2))
                pts = [QPointF(pt.x - 22 + i * 1.5, pt.y + 3.2 * math.sin(i * 0.75)) for i in range(15)]
                for a, b in zip(pts, pts[1:]):
                    p.drawLine(a, b)
            else:
                r = 4.2 if pt.kind == "alpha" else 2.6
                p.drawEllipse(QPointF(pt.x, pt.y), r, r)
            if not pt.alive and pt.stop_x is not None:   # frenada: destellito
                c2 = QColor(col)
                c2.setAlphaF(max(0.0, pt.fade * 0.6))
                p.setPen(QPen(c2, 1.5))
                p.setBrush(Qt.NoBrush)
                rr = 4 + (1 - pt.fade) * 10
                p.drawEllipse(QPointF(pt.x, pt.y), rr, rr)
        p.end()


class DoseBar(QWidget):
    """Barra apilada con el reparto de la dosis equivalente entre α, β y γ."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.shares: dict[str, float] = {}
        self.setFixedHeight(th.px(14))

    def set_shares(self, shares: dict[str, float]) -> None:
        self.shares = shares
        self.update()

    def paintEvent(self, ev) -> None:
        t = th.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        p.setPen(QPen(QColor(t.border), 1))
        p.setBrush(QColor(t.surface_alt))
        p.drawRoundedRect(r, 5, 5)
        clip = QPainterPath()
        clip.addRoundedRect(r, 5, 5)
        p.setClipPath(clip)
        p.setPen(Qt.NoPen)
        x = r.left()
        for k in KINDS:
            w = r.width() * self.shares.get(k, 0.0)
            if w > 0:
                p.setBrush(rad_color(k))
                p.drawRect(QRectF(x, r.top(), w, r.height()))
                x += w
        p.end()


def _mm(cm: float) -> str:
    mm = cm * 10
    if mm >= 10:
        return f"{repo.format_number(cm, 1)} cm"
    return f"{repo.format_number(mm, 2 if mm < 1 else 1)} mm"


def _cm(cm: float) -> str:
    return f"{repo.format_number(cm / 100, 2)} m" if cm >= 100 else f"{repo.format_number(cm, 0 if cm >= 10 else 1)} cm"


class ShieldTab(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.nuc: dk.Nuclide | None = None
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)

        side = QFrame()
        side.setObjectName("RadioPanel")
        sl = QVBoxLayout(side)
        sl.setContentsMargins(12, 10, 12, 10)
        sl.setSpacing(6)
        cap = QLabel("FUENTE")
        cap.setObjectName("RadioCaption")
        sl.addWidget(cap)
        self.src = QComboBox()
        self.src.addItem("Alfa, beta y gamma", "all")
        for k in KINDS:
            self.src.addItem(f"Solo {RAD_NAME[k].lower()}", k)
        self.src.addItem("La del isótopo elegido", "iso")
        self.src.currentIndexChanged.connect(self._apply)
        sl.addWidget(self.src)
        self.src_note = QLabel()
        self.src_note.setObjectName("Faint")
        self.src_note.setWordWrap(True)
        sl.addWidget(self.src_note)

        cap = QLabel("BLINDAJES")
        cap.setObjectName("RadioCaption")
        sl.addSpacing(6)
        sl.addWidget(cap)
        self.slots: list[tuple[QCheckBox, QComboBox, QDoubleSpinBox]] = []
        from .decay_tab import th_locale

        for i in range(SLOTS):
            row = QHBoxLayout()
            on = QCheckBox()
            on.setChecked(i < 2)
            mat = QComboBox()
            for m in dk.MATERIALS.values():
                mat.addItem(m.name, m.key)
            mat.setCurrentIndex(mat.findData(DEFAULT_LAYERS[i][0]))
            thick = QDoubleSpinBox()
            thick.setLocale(th_locale())
            thick.setRange(0.01, 2000)
            thick.setDecimals(2)
            thick.setSuffix(" mm")
            thick.setValue(DEFAULT_LAYERS[i][1])
            plain_spin(thick)
            for w in (on, mat, thick):
                sig = w.toggled if w is on else w.currentIndexChanged if w is mat else w.valueChanged
                sig.connect(self._apply)
            row.addWidget(on)
            row.addWidget(mat, 1)
            row.addWidget(thick)
            sl.addLayout(row)
            self.slots.append((on, mat, thick))

        cap = QLabel("DISTANCIA AL DETECTOR")
        cap.setObjectName("RadioCaption")
        sl.addSpacing(6)
        sl.addWidget(cap)
        drow = QHBoxLayout()
        self.dist = QSlider(Qt.Horizontal)
        self.dist.setRange(0, 100)     # 1 cm a 10 m, logarítmico
        self.dist.setValue(33)
        self.dist.valueChanged.connect(self._apply)
        self.dist_lbl = QLabel()
        self.dist_lbl.setMinimumWidth(th.px(60))
        drow.addWidget(self.dist, 1)
        drow.addWidget(self.dist_lbl)
        sl.addLayout(drow)

        cap = QLabel("LLEGA AL DETECTOR")
        cap.setObjectName("RadioCaption")
        sl.addSpacing(6)
        sl.addWidget(cap)
        g = QGridLayout()
        g.setHorizontalSpacing(8)
        self.out: dict[str, tuple[QLabel, QLabel]] = {}
        for i, k in enumerate(KINDS):
            name = QLabel(RAD_NAME[k])
            name.setStyleSheet(f"color: {rad_color(k).name()}; font-weight: 700;")
            a = QLabel()
            a.setObjectName("RadioValue")
            b = QLabel()
            b.setObjectName("Muted")
            g.addWidget(name, i * 2, 0)
            g.addWidget(a, i * 2, 1, Qt.AlignRight)
            g.addWidget(b, i * 2 + 1, 0, 1, 2)
            self.out[k] = (a, b)
        sl.addLayout(g)

        cap = QLabel("DAÑO EN EL CUERPO (SIEVERT)")
        cap.setObjectName("RadioCaption")
        sl.addSpacing(6)
        sl.addWidget(cap)
        self.where = QComboBox()
        self.where.addItem("Fuente afuera, en el detector", False)
        self.where.addItem("Respirada o tragada (adentro)", True)
        self.where.setToolTip("Adentro del cuerpo no hay blindaje ni distancia: cada partícula "
                              "deja toda su energía en tejido vivo")
        self.where.currentIndexChanged.connect(self._apply)
        sl.addWidget(self.where)
        self.dose_bar = DoseBar()
        sl.addWidget(self.dose_bar)
        self.dose_lbl = QLabel()
        self.dose_lbl.setTextFormat(Qt.RichText)
        self.dose_lbl.setWordWrap(True)
        sl.addWidget(self.dose_lbl)
        self.dose_note = QLabel()
        self.dose_note.setObjectName("Muted")
        self.dose_note.setWordWrap(True)
        sl.addWidget(self.dose_note)
        sl.addStretch(1)
        expl = QLabel("α (núcleos de helio) se frenan con una hoja de papel o unos centímetros de aire. "
                      "β (electrones) atraviesan el papel pero no unos milímetros de aluminio. "
                      "γ (luz de muy alta energía) nunca se frena del todo: cada «capa hemirreductora» "
                      "la reduce a la mitad (≈ 1 cm de plomo, ≈ 6 cm de hormigón). "
                      "Lejos de la fuente llega menos por la ley de la inversa del cuadrado.")
        expl.setObjectName("Faint")
        expl.setWordWrap(True)
        sl.addWidget(expl)
        # el panel crece con la letra grande: si no entra a lo alto, se desplaza
        scroll = QScrollArea()
        scroll.setWidget(side)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background: transparent; }")
        scroll.viewport().setAutoFillBackground(False)
        scroll.setFixedWidth(th.px(356))
        root.addWidget(scroll)

        self.view = ShieldView()
        root.addWidget(self.view, 1)
        self._apply()

    def set_nuclide(self, nuc: dk.Nuclide) -> None:
        self.nuc = nuc
        self._apply()

    def _distance_cm(self) -> float:
        return 10 ** (self.dist.value() / 100 * 3)       # 1 cm … 1000 cm

    def _apply(self, *_a) -> None:
        mode = self.src.currentData()
        if mode == "all":
            kinds = {k: True for k in KINDS}
            self.src_note.setText("Una fuente mezclada, para comparar.")
        elif mode == "iso":
            rads = self.nuc.radiations() if self.nuc else set()
            kinds = {k: k in rads for k in KINDS}
            if self.nuc is not None:
                names = ", ".join(RAD_GLYPH[k] for k in KINDS if k in rads) or "nada"
                self.src_note.setText(f"{self.nuc.long_name} emite {names}.")
        else:
            kinds = {k: k == mode for k in KINDS}
            self.src_note.setText("")
        layers = []
        for on, mat, thick in self.slots:
            mat.setEnabled(on.isChecked())
            thick.setEnabled(on.isChecked())
            if on.isChecked():
                layers.append((mat.currentData(), thick.value() / 10))
        d = self._distance_cm()
        self.dist_lbl.setText(_cm(d))
        self.view.configure(kinds, layers, d)
        arriving = {k: 0.0 for k in KINDS}
        for k in KINDS:
            r = dk.shield(k, layers, d)
            a, b = self.out[k]
            if not kinds[k]:
                a.setText("—")
                b.setText("(la fuente no emite)")
                continue
            a.setText(_pct(r["total"]))
            b.setText(f"blindaje {_pct(r['shield'] / max(r['air'], 1e-300))} · aire {_pct(r['air'])} · "
                      f"distancia {_pct(r['geometry'])}")
            arriving[k] = r["total"]
        self._update_dose(kinds, arriving)

    def _update_dose(self, kinds: dict[str, bool], arriving: dict[str, float]) -> None:
        """Reparto de la dosis equivalente (energía × factor w_R) entre lo que llega."""
        inside = bool(self.where.currentData())
        source = {k: (1.0 if kinds[k] else 0.0) for k in KINDS} if inside else arriving
        shares = dk.equivalent_dose_shares(source, inside=inside)
        self.dose_bar.set_shares(shares)
        if not any(shares.values()):
            self.dose_lbl.setText("Con este blindaje no llega nada que cuente.")
            self.dose_note.setText("")
            return
        parts = []
        for k in KINDS:
            if kinds[k]:
                col = rad_color(k).name()
                parts.append(f"<span style='color:{col}; font-weight:700'>{RAD_GLYPH[k]}</span> "
                             f"{_pct(shares[k])}")
        top = max(KINDS, key=lambda k: shares[k])
        self.dose_lbl.setText(" · ".join(parts) + f"<br>Lo que más daña acá: <b>{RAD_NAME[top].lower()}</b>")
        w = dk.RADIATION_WEIGHT
        if inside:
            self.dose_note.setText(
                f"Cada gray de α cuenta ×{repo.format_number(w['alpha'], 0)} en sievert (β y γ, ×1): "
                "por eso el radón o el polonio son tan peligrosos si se respiran o se tragan.")
        else:
            self.dose_note.setText(
                "Afuera, las α casi nunca cruzan la capa de piel muerta; lo que preocupa es β y γ. "
                "Reparto aproximado con energías típicas, no una dosis absoluta.")


def _pct(v: float) -> str:
    if v <= 0 or v < 1e-12:
        return "0 %"
    if v >= 0.01:
        return f"{repo.format_number(v * 100, 1)} %"
    return f"{dk.format_sci(v * 100)} %"
