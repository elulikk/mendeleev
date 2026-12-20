"""Pestaña Decaimiento: muestra de átomos animada, paso del tiempo, N(t), actividad y Geiger."""
from __future__ import annotations

import bisect
import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
    QSlider, QVBoxLayout, QWidget,
)

from ...core import decay as dk
from ...core import repository as repo
from .. import settings as st
from .. import theme as th
from .common import (
    RAD_GLYPH, draw_trefoil, human_ticks, member_color, plain_spin, play_click, rad_color, ui_font,
)

N_PARTICLES = 400
SLIDER_MAX = 1000
FPS_MS = 33
FLASH_MS = 650
SPEEDS = (   # (texto, modo, valor): log = décadas de tiempo por segundo; lin = segundos simulados por segundo
    ("Tiempo real", "lin", 1.0),
    ("1 minuto por segundo", "lin", 60.0),
    ("Lenta", "log", 0.15),
    ("Normal", "log", 0.4),
    ("Rápida", "log", 1.0),
)


def pct(v: float) -> str:
    if v >= 0.9995:
        return "100 %"
    if v >= 0.001:
        return f"{repo.format_number(v * 100, 1)} %"
    if v <= 0:
        return "0 %"
    return f"{dk.format_sci(v * 100)} %"


# ---------------------------------------------------------------- muestra
class SampleView(QWidget):
    """Los átomos de la muestra: un punto por átomo, del color del nucleido en que está ahora.
    Al decaer destellan con el color de la radiación (α coral, β azul, γ violeta)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(260, 220)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.chain: dk.Chain | None = None
        self.hist: list[list[dk.Event]] = []
        self.times: list[list[float]] = []     # tiempos de eventos por átomo (para bisect)
        self.state: list[int] = []
        self.t = 0.0
        self._pos: list[QPointF] = []
        self._flashes: list[tuple[QPointF, QColor, str, float]] = []
        self._timer = QTimer(self, interval=FPS_MS, timeout=self._tick)
        self.per_point = 1.0

    def set_chain(self, chain: dk.Chain, hist: list[list[dk.Event]]) -> None:
        self.chain = chain
        self.hist = hist
        self.times = [[e.t for e in h] for h in hist]
        self.t = 0.0
        self.state = [0] * len(hist)
        self._flashes.clear()
        self._layout()
        self.update()

    def set_time(self, t: float, flashes: bool = True) -> int:
        """Lleva la muestra al tiempo t. Devuelve cuántos átomos decayeron en el salto."""
        old = self.t
        self.t = t
        fresh = []
        for i, (h, ts) in enumerate(zip(self.hist, self.times)):
            k = bisect.bisect_right(ts, t)
            self.state[i] = h[k - 1].dst if k else 0
            if flashes and t > old and k:
                j = bisect.bisect_right(ts, old)
                for e in h[j:k]:
                    fresh.append((i, e))
        if fresh:
            if len(fresh) > 70:
                fresh = random.sample(fresh, 70)
            now = time.monotonic()
            for i, e in fresh:
                if i < len(self._pos):
                    m = dk.Mode(e.kind, 1.0, None)
                    rad = m.radiation if e.kind != "SF" else "gamma"
                    self._flashes.append((self._pos[i], rad_color(rad), RAD_GLYPH.get(rad, ""),
                                          now + random.random() * 0.12))
            if not self._timer.isActive():
                self._timer.start()
        self.update()
        return len(fresh)

    def _tick(self) -> None:
        now = time.monotonic()
        self._flashes = [f for f in self._flashes if now - f[3] < FLASH_MS / 1000]
        if not self._flashes:
            self._timer.stop()
        self.update()

    def resizeEvent(self, ev) -> None:
        self._layout()
        super().resizeEvent(ev)

    def _layout(self) -> None:
        n = len(self.hist) or N_PARTICLES
        r = self._box()
        cols = max(1, round(math.sqrt(n * r.width() / max(1.0, r.height()))))
        rows = math.ceil(n / cols)
        dx, dy = r.width() / cols, r.height() / rows
        rnd = random.Random(42)
        self._pos = []
        for i in range(n):
            cx = r.left() + (i % cols + 0.5) * dx + (rnd.random() - 0.5) * dx * 0.5
            cy = r.top() + (i // cols + 0.5) * dy + (rnd.random() - 0.5) * dy * 0.5
            self._pos.append(QPointF(cx, cy))
        self._dot = max(2.0, min(dx, dy) * 0.33)

    def _box(self) -> QRectF:
        return QRectF(14, 30, max(10, self.width() - 28), max(10, self.height() - 44))

    def paintEvent(self, ev) -> None:
        t = th.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        bg = QColor(t.surface_alt)
        p.setPen(QPen(QColor(t.border), 1))
        p.setBrush(bg)
        p.drawRoundedRect(QRectF(4, 22, self.width() - 8, self.height() - 26), 12, 12)
        p.setPen(QColor(t.text_muted))
        p.setFont(ui_font(9))
        txt = (f"Muestra: {len(self.hist)} átomos dibujados"
               + (f" · cada punto ≈ {dk.format_sci(self.per_point)} átomos" if self.per_point > 1.5 else ""))
        p.drawText(QRectF(8, 0, self.width() - 16, 20), Qt.AlignLeft | Qt.AlignVCenter, txt)
        if self.chain is None:
            p.end()
            return
        cols = [member_color(i, m) for i, m in enumerate(self.chain.members)]
        p.setPen(Qt.NoPen)
        d = self._dot
        for pos, s in zip(self._pos, self.state):
            if s < 0:
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor(t.text_faint), 1))
                p.drawEllipse(pos, d * 0.6, d * 0.6)
                p.setPen(Qt.NoPen)
                continue
            p.setBrush(cols[s])
            p.drawEllipse(pos, d, d)
        now = time.monotonic()
        p.setFont(ui_font(9, True))
        for pos, col, glyph, born in self._flashes:
            k = (now - born) / (FLASH_MS / 1000)
            if k < 0:
                continue
            c = QColor(col)
            c.setAlphaF(max(0.0, 1 - k))
            p.setPen(QPen(c, 2))
            p.setBrush(Qt.NoBrush)
            rr = d + k * d * 5
            p.drawEllipse(pos, rr, rr)
            if glyph and k < 0.7:
                p.setPen(c)
                p.drawText(QPointF(pos.x() + rr * 0.7, pos.y() - rr * 0.7), glyph)
        p.end()


# ---------------------------------------------------------------- gráfico
class DecayPlot(QWidget):
    """N(t)/N₀ de cada miembro de la cadena, con el tiempo en escala logarítmica."""

    timePicked = Signal(float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(220)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMouseTracking(True)
        self.setCursor(Qt.CrossCursor)
        self.chain: dk.Chain | None = None
        self.times: list[float] = []
        self.values: list[list[float]] = []
        self.t = 0.0
        self.lo, self.hi = 1.0, 10.0
        self.log_y = False
        self._hover: float | None = None
        self._shown: list[int] = []
        self.exact = None       # función t -> fracciones exactas (Bateman), para leyenda y lectura

    def set_data(self, chain: dk.Chain, times: list[float], values: list[list[float]]) -> None:
        self.chain, self.times, self.values = chain, times, values
        self.lo, self.hi = times[0], times[-1]
        # miembros que llegan a verse (en lineal: más de 0,5 %)
        k = len(chain.members)
        peak = [max(v[i] for v in values) for i in range(k)]
        self._shown = [i for i in range(k) if peak[i] > (1e-9 if self.log_y else 0.005)]
        self._peak = peak
        self.update()

    def set_log_y(self, on: bool) -> None:
        self.log_y = on
        if self.chain is not None:
            self.set_data(self.chain, self.times, self.values)

    def set_time(self, t: float) -> None:
        self.t = t
        self.update()

    # geometría
    def _plot_rect(self) -> QRectF:
        legend_w = 180
        return QRectF(52, 12, max(40, self.width() - 52 - legend_w - 16), max(40, self.height() - 12 - 40))

    def _x(self, t: float, r: QRectF) -> float:
        t = min(max(t, self.lo), self.hi)
        return r.left() + (math.log10(t) - math.log10(self.lo)) / (math.log10(self.hi) - math.log10(self.lo)) * r.width()

    def _t(self, x: float, r: QRectF) -> float:
        f = min(1.0, max(0.0, (x - r.left()) / r.width()))
        return 10 ** (math.log10(self.lo) + f * (math.log10(self.hi) - math.log10(self.lo)))

    def _y(self, v: float, r: QRectF) -> float:
        if self.log_y:
            lv = math.log10(max(v, 1e-9))
            f = (lv + 9) / 9
        else:
            f = v
        return r.bottom() - min(1.0, max(0.0, f)) * r.height()

    def mousePressEvent(self, ev) -> None:
        if ev.button() == Qt.LeftButton and self.chain is not None:
            self.timePicked.emit(self._t(ev.position().x(), self._plot_rect()))

    def mouseMoveEvent(self, ev) -> None:
        r = self._plot_rect()
        x = ev.position().x()
        if self.chain is not None and r.left() <= x <= r.right():
            self._hover = self._t(x, r)
            if ev.buttons() & Qt.LeftButton:
                self.timePicked.emit(self._hover)
        else:
            self._hover = None
        self.update()

    def leaveEvent(self, ev) -> None:
        self._hover = None
        self.update()

    def paintEvent(self, ev) -> None:
        t = th.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self._plot_rect()
        p.setPen(QPen(QColor(t.border), 1))
        p.setBrush(QColor(t.surface_alt))
        p.drawRoundedRect(r.adjusted(-2, -2, 2, 2), 6, 6)
        p.setFont(ui_font(8.5))
        if self.chain is None:
            p.end()
            return
        # grilla
        grid = QColor(t.border)
        for v, label in human_ticks(self.lo, self.hi):
            x = self._x(v, r)
            p.setPen(QPen(grid, 1, Qt.DotLine))
            p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
            p.setPen(QColor(t.text_muted))
            p.drawText(QRectF(x - 50, r.bottom() + 4, 100, 16), Qt.AlignHCenter | Qt.AlignTop, label)
        yt = ([(10.0 ** -e, f"10⁻{str(e).translate(dk.SUP)}" if e else "1") for e in range(0, 10, 3)]
              if self.log_y else [(v / 4, f"{v * 25} %") for v in range(5)])
        for v, label in yt:
            y = self._y(v, r)
            p.setPen(QPen(grid, 1, Qt.DotLine))
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
            p.setPen(QColor(t.text_muted))
            p.drawText(QRectF(0, y - 8, r.left() - 6, 16), Qt.AlignRight | Qt.AlignVCenter, label)
        p.setPen(QColor(t.text_faint))
        p.drawText(QRectF(r.left(), r.bottom() + 20, r.width(), 16), Qt.AlignHCenter,
                   "tiempo (escala logarítmica) · clic o arrastre para moverte")
        # curvas
        p.save()
        p.setClipRect(r.adjusted(-1, -3, 1, 1))
        for i in self._shown:
            col = member_color(i, self.chain.members[i])
            path = QPainterPath()
            for j, (tt, vals) in enumerate(zip(self.times, self.values)):
                pt = QPointF(self._x(tt, r), self._y(vals[i], r))
                if j == 0:
                    path.moveTo(pt)
                else:
                    path.lineTo(pt)
            p.setPen(QPen(col, 2.4 if i == 0 else 1.8))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
        p.restore()
        # tiempo actual
        if self.t > 0:
            x = self._x(self.t, r)
            p.setPen(QPen(QColor(t.accent), 2))
            p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
        # leyenda
        lx = r.right() + 14
        ly = r.top()
        p.setFont(ui_font(9))
        now_vals = self._interp(self.t if self.t > 0 else self.lo)
        for i in self._shown[:14]:
            m = self.chain.members[i]
            col = member_color(i, m)
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            p.drawRoundedRect(QRectF(lx, ly + 4, 10, 10), 2, 2)
            p.setPen(QColor(t.text))
            p.drawText(QRectF(lx + 16, ly, 70, 18), Qt.AlignLeft | Qt.AlignVCenter, m.label)
            p.setPen(QColor(t.text_muted))
            p.drawText(QRectF(lx + 64, ly, 104, 18), Qt.AlignRight | Qt.AlignVCenter, pct(now_vals[i]))
            ly += 19
        hidden = len(self.chain.members) - len(self._shown)
        if hidden:
            p.setPen(QColor(t.text_faint))
            p.drawText(QRectF(lx, ly + 2, 170, 40), Qt.TextWordWrap,
                       f"+{hidden} de vida muy corta" + ("" if self.log_y else " (usá escala log)"))
        # lectura bajo el mouse
        if self._hover is not None:
            x = self._x(self._hover, r)
            p.setPen(QPen(QColor(t.text_faint), 1, Qt.DashLine))
            p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
            vals = self._interp(self._hover)
            top = sorted(self._shown, key=lambda i: -vals[i])[:4]
            lines = [dk.format_duration(self._hover)] + [f"{self.chain.members[i].label}: {pct(vals[i])}"
                                                         for i in top]
            p.setFont(ui_font(8.5))
            fm = p.fontMetrics()
            w = max(fm.horizontalAdvance(s) for s in lines) + 16
            h = len(lines) * (fm.height() + 1) + 8
            bx = x + 10 if x + 10 + w < r.right() else x - 10 - w
            box = QRectF(bx, r.top() + 6, w, h)
            p.setPen(QPen(QColor(t.border), 1))
            p.setBrush(QColor(t.surface))
            p.drawRoundedRect(box, 6, 6)
            p.setPen(QColor(t.text))
            for k, s in enumerate(lines):
                p.drawText(QPointF(box.left() + 8, box.top() + 4 + fm.ascent() + k * (fm.height() + 1)), s)
        p.end()

    def _interp(self, tt: float) -> list[float]:
        if self.exact is not None:
            return self.exact(tt)
        if not self.times:
            return []
        j = bisect.bisect_left(self.times, tt)
        j = min(max(j, 0), len(self.times) - 1)
        return self.values[j]


# ---------------------------------------------------------------- Geiger
class GeigerCounter(QWidget):
    """Contador Geiger: aguja en escala logarítmica de actividad, luz que parpadea con cada cuenta
    y clic sonoro opcional. La tasa de clics es logarítmica (si no, una muestra real no se oiría
    como clics sino como un zumbido)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(200, 118)
        self.setMaximumHeight(130)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.bq = 0.0
        self.sound = False
        self._led = 0.0
        self._jit = 0.0
        self._next = math.inf
        self._timer = QTimer(self, interval=FPS_MS, timeout=self._tick)
        self._rng = random.Random()

    def set_activity(self, bq: float) -> None:
        self.bq = max(0.0, bq)
        self._schedule()
        if not self._timer.isActive() and self.isVisible():
            self._timer.start()
        self.update()

    def _rate(self) -> float:
        return 0.0 if self.bq <= 0 else min(22.0, 0.3 + 1.6 * math.log10(1 + self.bq))

    def _schedule(self) -> None:
        r = self._rate()
        self._next = time.monotonic() + self._rng.expovariate(r) if r > 0 else math.inf

    def showEvent(self, ev) -> None:
        self._timer.start()
        super().showEvent(ev)

    def hideEvent(self, ev) -> None:
        self._timer.stop()
        super().hideEvent(ev)

    def _tick(self) -> None:
        now = time.monotonic()
        if now >= self._next:
            self._led = 1.0
            self._jit = (self._rng.random() - 0.5) * 0.06
            if self.sound:
                play_click()
            self._schedule()
        self._led = max(0.0, self._led - 0.18)
        self._jit *= 0.7
        self.update()

    def paintEvent(self, ev) -> None:
        t = th.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        body = QRectF(4, 4, w - 8, h - 8)
        p.setPen(QPen(QColor(t.border), 1))
        p.setBrush(QColor(t.surface_alt))
        p.drawRoundedRect(body, 12, 12)
        # dial
        cx, cy = body.left() + body.width() * 0.42, body.bottom() - 18
        rad = min(body.width() * 0.36, body.height() - 34)
        arc = QRectF(cx - rad, cy - rad, 2 * rad, 2 * rad)
        p.setPen(QPen(QColor(t.text_faint), 6, Qt.SolidLine, Qt.FlatCap))
        p.drawArc(arc, 20 * 16, 140 * 16)
        p.setPen(QPen(QColor("#c2410c"), 6, Qt.SolidLine, Qt.FlatCap))   # zona alta en naranja oscuro
        p.drawArc(arc, 20 * 16, 35 * 16)
        p.setFont(ui_font(7.5))
        p.setPen(QColor(t.text_muted))
        for e in (0, 5, 10, 15):
            f = e / 15
            ang = math.radians(160 - f * 140)
            x, y = cx + math.cos(ang) * (rad + 10), cy - math.sin(ang) * (rad + 10)
            p.drawText(QRectF(x - 20, y - 8, 40, 16), Qt.AlignCenter,
                       "1" if e == 0 else f"10{str(e).translate(dk.SUP)}")
        f = min(1.0, max(0.0, math.log10(1 + self.bq) / 15)) + self._jit
        ang = math.radians(160 - f * 140)
        tip = QPointF(cx + math.cos(ang) * (rad - 6), cy - math.sin(ang) * (rad - 6))
        p.setPen(QPen(QColor(t.text), 2.2, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(cx, cy), tip)
        p.setBrush(QColor(t.text))
        p.drawEllipse(QPointF(cx, cy), 4, 4)
        # luz y trébol
        lx, ly = body.right() - 28, body.top() + 26
        led = QColor("#e5484d")
        led.setAlphaF(0.25 + 0.75 * self._led)
        p.setPen(QPen(QColor(t.border), 1))
        p.setBrush(led)
        p.drawEllipse(QPointF(lx, ly), 9, 9)
        draw_trefoil(p, QPointF(lx, ly + 40), 13)
        p.setPen(QColor(t.text_muted))
        p.setFont(ui_font(8))
        p.drawText(QRectF(body.left() + 8, body.top() + 4, body.width() - 60, 16), Qt.AlignLeft, "Bq (log)")
        p.end()


# ---------------------------------------------------------------- pestaña
def _readout(grid: QGridLayout, row: int, label: str) -> QLabel:
    k = QLabel(label)
    k.setObjectName("Muted")
    v = QLabel("—")
    v.setObjectName("RadioValue")
    v.setTextInteractionFlags(Qt.TextSelectableByMouse)
    v.setMinimumHeight(th.px(22))
    k.setMinimumHeight(th.px(22))
    grid.addWidget(k, row, 0)
    grid.addWidget(v, row, 1)
    return v


class DecayTab(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.nuc: dk.Nuclide | None = None
        self.chain: dk.Chain | None = None
        self.bat: dk.Bateman | None = None
        self.n0 = 1.0
        self.t = 0.0
        self.lo, self.hi = 1.0, 10.0
        self._last_tick = 0.0
        self._timer = QTimer(self, interval=FPS_MS, timeout=self._advance)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        intro = QLabel("Cada punto representa un átomo. Con el tiempo, algunos cambian solos y se convierten en otro elemento; la animación muestra ese cambio y el gráfico cuenta cuántos quedan.")
        intro.setObjectName("Faint")
        intro.setWordWrap(True)
        root.addWidget(intro)

        top = QHBoxLayout()
        top.setSpacing(12)
        self.sample = SampleView()
        top.addWidget(self.sample, 3)

        side = QFrame()
        side.setObjectName("RadioPanel")
        sl = QVBoxLayout(side)
        sl.setContentsMargins(12, 10, 12, 10)
        sl.setSpacing(6)
        cap = QLabel("CANTIDAD INICIAL")
        cap.setObjectName("RadioCaption")
        sl.addWidget(cap)
        qrow = QHBoxLayout()
        self.qty = QDoubleSpinBox()
        self.qty.setLocale(th_locale())
        self.qty.setDecimals(3)
        self.qty.setRange(0.001, 1e6)
        self.qty.setValue(1.0)
        plain_spin(self.qty)
        self.qty.valueChanged.connect(self._on_qty)
        self.unit = QComboBox()
        for text, key in (("gramos", "g"), ("moles", "mol"), ("× 10²³ átomos", "atoms"), ("átomos", "few")):
            self.unit.addItem(text, key)
        self.unit.currentIndexChanged.connect(self._on_unit)
        qrow.addWidget(self.qty, 1)
        qrow.addWidget(self.unit)
        sl.addLayout(qrow)
        cap = QLabel("AHORA")
        cap.setObjectName("RadioCaption")
        sl.addSpacing(4)
        sl.addWidget(cap)
        g = QGridLayout()
        g.setHorizontalSpacing(10)
        g.setVerticalSpacing(3)
        self.r_time = _readout(g, 0, "Tiempo")
        self.r_hl = _readout(g, 1, "Vidas medias")
        self.r_left = _readout(g, 2, "Queda del padre")
        self.r_atoms = _readout(g, 3, "Átomos del padre")
        self.r_mass = _readout(g, 4, "Masa del padre")
        self.r_act = _readout(g, 5, "Actividad")
        self.r_end = _readout(g, 6, "Producto final")
        g.setColumnStretch(1, 1)
        sl.addLayout(g)
        sl.addStretch(1)
        self.geiger = GeigerCounter()
        sl.addWidget(self.geiger)
        self.sound = QCheckBox("Clic sonoro del Geiger")
        self.sound.setToolTip("Hace sonar un clic por cada cuenta (apagado por defecto)")
        self.sound.setChecked(st.get_bool("radio/sonido", False))
        self.sound.toggled.connect(self._on_sound)
        self.geiger.sound = self.sound.isChecked()
        sl.addWidget(self.sound)
        side.setFixedWidth(th.px(330))
        top.addWidget(side)
        root.addLayout(top, 5)

        # barra del tiempo
        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.play = QPushButton("▶  Reproducir")
        self.play.setObjectName("Primary")
        self.play.setMinimumWidth(th.px(130))
        self.play.setToolTip("Hacer correr el tiempo (Espacio)")
        self.play.clicked.connect(self.toggle_play)
        bar.addWidget(self.play)
        self.speed = QComboBox()
        for text, mode, v in SPEEDS:
            self.speed.addItem(text, (mode, v))
        self.speed.setCurrentIndex(3)
        self.speed.setToolTip("Velocidad: en tiempo real, o recorriendo décadas de tiempo por segundo")
        bar.addWidget(self.speed)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, SLIDER_MAX)
        self.slider.setToolTip("Tiempo transcurrido (escala logarítmica)")
        self.slider.valueChanged.connect(self._on_slider)
        bar.addWidget(self.slider, 1)
        self.t_label = QLabel("0 s")
        self.t_label.setObjectName("RadioBig")
        self.t_label.setMinimumWidth(th.px(220))
        self.t_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        bar.addWidget(self.t_label)
        self.step_hl = QPushButton("+ 1 vida media")
        self.step_hl.setToolTip("Avanzar exactamente una vida media del isótopo padre")
        self.step_hl.clicked.connect(self.advance_half_life)
        bar.addWidget(self.step_hl)
        reset = QPushButton("⟲  Reiniciar")
        reset.setToolTip("Volver a t = 0")
        reset.clicked.connect(lambda: self.set_time(0.0, flashes=False))
        bar.addWidget(reset)
        root.addLayout(bar)

        plot_box = QVBoxLayout()
        plot_box.setSpacing(2)
        ph = QHBoxLayout()
        cap = QLabel("CANTIDAD DE CADA NUCLEIDO DE LA CADENA")
        cap.setObjectName("RadioCaption")
        ph.addWidget(cap)
        ph.addStretch(1)
        self.logy = QCheckBox("Eje vertical logarítmico")
        self.logy.setToolTip("Muestra también los nucleidos de vida muy corta, que en escala lineal no se ven")
        self.logy.toggled.connect(lambda on: self.plot.set_log_y(on))
        ph.addWidget(self.logy)
        plot_box.addLayout(ph)
        self.plot = DecayPlot()
        self.plot.timePicked.connect(lambda tt: self.set_time(tt, flashes=False))
        plot_box.addWidget(self.plot, 1)
        root.addLayout(plot_box, 4)

    # ------------------------------------------------------------ datos
    def set_nuclide(self, nuc: dk.Nuclide) -> None:
        self.stop()
        self.nuc = nuc
        self.chain = dk.build_chain(nuc)
        self.bat = dk.Bateman(self.chain, 1.0)
        self.lo, self.hi = dk.time_range(self.chain)
        n = 260
        a, b = math.log10(self.lo), math.log10(self.hi)
        times = [10 ** (a + (b - a) * i / (n - 1)) for i in range(n)]
        self.plot.exact = self.bat.at
        self.plot.set_data(self.chain, times, self.bat.curves(times))
        hist = dk.sample_histories(self.chain, N_PARTICLES, seed=nuc.z * 1000 + nuc.a)
        self.sample.set_chain(self.chain, hist)
        self._recompute_n0()
        self.set_time(0.0, flashes=False)

    def _recompute_n0(self) -> None:
        if self.nuc is None:
            return
        v, u = self.qty.value(), self.unit.currentData()
        self.n0 = {"g": lambda: dk.atoms_from_grams(v, self.nuc.mass), "mol": lambda: dk.atoms_from_moles(v),
                   "atoms": lambda: v * 1e23, "few": lambda: max(1.0, round(v))}[u]()
        self.sample.per_point = self.n0 / N_PARTICLES
        self.sample.update()

    def _on_qty(self, _v) -> None:
        self._recompute_n0()
        self._refresh()

    def _on_unit(self, _i) -> None:
        few = self.unit.currentData() == "few"
        self.qty.setDecimals(0 if few else 3)
        if few and self.qty.value() < 1:
            self.qty.setValue(1000)
        self._recompute_n0()
        self._refresh()

    def _on_sound(self, on: bool) -> None:
        self.geiger.sound = on
        st.put("radio/sonido", on)

    # ------------------------------------------------------------ tiempo
    def _slider_to_t(self, s: int) -> float:
        if s <= 0:
            return 0.0
        a, b = math.log10(self.lo), math.log10(self.hi)
        return 10 ** (a + (b - a) * s / SLIDER_MAX)

    def _t_to_slider(self, t: float) -> int:
        if t <= 0:
            return 0
        a, b = math.log10(self.lo), math.log10(self.hi)
        return max(1, min(SLIDER_MAX, round((math.log10(max(t, self.lo)) - a) / (b - a) * SLIDER_MAX)))

    def _on_slider(self, s: int) -> None:
        if self._t_to_slider(self.t) != s:
            self.set_time(self._slider_to_t(s), flashes=False)

    def set_time(self, t: float, flashes: bool = True) -> None:
        if self.chain is None:
            return
        self.t = max(0.0, min(t, self.hi))
        self.sample.set_time(self.t, flashes)
        self.plot.set_time(self.t)
        self.slider.blockSignals(True)
        self.slider.setValue(self._t_to_slider(self.t))
        self.slider.blockSignals(False)
        self._refresh()

    def advance_half_life(self) -> None:
        if self.nuc is not None and self.nuc.half_life:
            self.set_time(self.t + self.nuc.half_life)

    def toggle_play(self) -> None:
        if self._timer.isActive():
            self.stop()
        else:
            if self.t >= self.hi * 0.999:
                self.set_time(0.0, flashes=False)
            self._last_tick = time.monotonic()
            self._timer.start()
            self.play.setText("❚❚  Pausa")

    def stop(self) -> None:
        self._timer.stop()
        self.play.setText("▶  Reproducir")

    def _advance(self) -> None:
        now = time.monotonic()
        dt = min(0.2, now - self._last_tick)
        self._last_tick = now
        mode, v = self.speed.currentData()
        if mode == "lin":
            t = self.t + v * dt
        else:
            t = 10 ** (math.log10(max(self.t, self.lo)) + v * dt) if self.t > 0 else self.lo
        if t >= self.hi:
            t = self.hi
            self.stop()
        self.set_time(t)

    # ------------------------------------------------------------ lecturas
    def _refresh(self) -> None:
        if self.bat is None or self.nuc is None:
            return
        frac = self.bat.at(self.t)
        n = [x * self.n0 for x in frac]
        nuc = self.nuc
        self.t_label.setText(dk.format_duration(self.t))
        self.r_time.setText(dk.format_duration(self.t))
        k = self.t / nuc.half_life if nuc.half_life else 0.0
        self.r_hl.setText(repo.format_number(k, 2) if k == 0 or 0.01 <= k < 1e4 else dk.format_sci(k))
        self.r_left.setText(pct(frac[0]))
        self.r_atoms.setText(dk.format_sci(n[0]))
        act = self.bat.activity(self.t, n)
        self.r_act.setText(dk.format_sci(act, "Bq"))
        self.r_act.setToolTip(f"{dk.format_sci(act / 3.7e10, 'Ci')} (curie) · 1 Bq = una desintegración por segundo")
        self.r_mass.setText(dk.format_sci(dk.grams_from_atoms(n[0], nuc.mass), "g"))
        ends = [i for i, m in enumerate(self.chain.members) if not m.radioactive]
        if ends:
            txt = " + ".join(f"{self.chain.members[i].label} {pct(frac[i])}" for i in ends[:2])
        else:
            txt = "—"
        self.r_end.setText(txt)
        self.geiger.set_activity(act)


def th_locale():
    from PySide6.QtCore import QLocale

    return QLocale(QLocale.Spanish, QLocale.Argentina)
