"""Experimento de Rutherford (lámina de oro), pestaña del módulo de Radiactividad.

Separación:
- `core/rutherford.py` hace la física y la estadística (`Tally`), sin Qt.
- `ChamberView` pinta la cámara (vista del aparato o zoom al núcleo) con QPainter. El fondo
  estático va a un QPixmap que solo se rehace al cambiar tamaño, tema, modo o lámina; cada cuadro
  pinta solo las partículas y los destellos.
- `HistogramView` pinta conteos contra la curva teórica.
- `RutherfordPanel` arma los controles y lleva el reloj: dispara α según el ritmo, alimenta el
  `Tally` y avisa a las vistas. El reloj se apaga solo cuando no hay nada que mover.
"""
from __future__ import annotations

import math
import random

from PySide6.QtCore import QElapsedTimer, QLocale, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor, QFont, QFontMetricsF, QKeySequence, QPainter, QPainterPath, QPen, QPixmap, QPolygonF,
    QRadialGradient, QShortcut,
)
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QCompleter, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QPushButton, QScrollArea, QSizePolicy, QSlider, QToolButton, QVBoxLayout, QWidget,
)

from ...core import repository as repo
from ...core import rutherford as ru
from .. import theme as th

AR = QLocale(QLocale.Spanish, QLocale.Argentina)
MAX_FLIGHT = 70          # α animadas a la vez en la vista del aparato (el resto solo destella)
MAX_FLASH = 260
MAX_DOTS = 900           # marcas tenues que quedan en la pantalla
FLIGHT_S = 1.5           # lo que tarda una α de la fuente a la pantalla
FLASH_S = 0.9
ZOOM_RATE = 4.0          # α por segundo en el zoom al núcleo (para que se lean de a una)
ZOOM_TRAVEL_S = 2.6
ZOOM_FADE_S = 2.2
BURST = 10_000
ENERGY_PRESETS = ((5.3, "Polonio-210"), (7.7, "Radio C′ (como Geiger y Marsden)"))

# Colores de la cámara (siempre oscura: es un recinto al vacío). Sin amarillo.
ALPHA_COL = QColor("#ff8a3d")       # partículas α: naranja
FLASH_COL = QColor("#6dffb0")       # centelleo del sulfuro de zinc: verde
NUCLEUS_COL = QColor("#e5574a")
FOIL_COL = QColor("#b08458")        # lámina metálica: bronce apagado
CHAMBER_BG = {"pergamino": "#1f1710", "oscuro": "#090b10", "claro": "#141821"}


def fmt(v: float, decimals: int | None = 0) -> str:
    return repo.format_number(v, decimals)


def _sprite(color: QColor, radius: int) -> QPixmap:
    """Brillo redondo prerenderizado: se dibuja con drawPixmap en vez de un gradiente por cuadro."""
    size = radius * 2
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    g = QRadialGradient(QPointF(radius, radius), radius)
    core = QColor(255, 255, 255, 255)
    g.setColorAt(0.0, core)
    c = QColor(color)
    g.setColorAt(0.18, c)
    c.setAlpha(90)
    g.setColorAt(0.45, c)
    c.setAlpha(0)
    g.setColorAt(1.0, c)
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawEllipse(0, 0, size, size)
    p.end()
    return pm


class Flight:
    """Una α en vuelo en la vista del aparato."""
    __slots__ = ("angle", "jit", "t0")

    def __init__(self, angle: float, jit: float, t0: float) -> None:
        self.angle = angle      # desvío con signo (rad): + hacia arriba
        self.jit = jit          # corrimiento dentro del haz (px)
        self.t0 = t0


class Track:
    """Una α en el zoom al núcleo: camino precalculado en fm, a tiempos iguales."""
    __slots__ = ("pts", "t0")

    def __init__(self, pts: list[tuple[float, float]], t0: float) -> None:
        self.pts = pts
        self.t0 = t0


# ====================================================================== cámara
class ChamberView(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(520, 420)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.model = ru.RUTHERFORD
        self.z = 79
        self.energy = 7.7
        self.symbol = "Au"
        self.name = "oro"
        self.mass = 197.0
        self.zoom = False
        self.now = 0.0
        self._flights: list[Flight] = []
        self._flashes: list[tuple[float, float, float]] = []   # x, y (px), t0
        self._dots: list[QPointF] = []
        self._tracks: list[Track] = []
        self._bg: QPixmap | None = None
        self._rng = random.Random()
        self._geo = (0.0, 0.0, 1.0, 0.0)
        self._restyle()

    # ---------------------------------------------------------- configuración
    def set_physics(self, model: str, z: int, energy: float, symbol: str, name: str, mass: float) -> None:
        self.model, self.z, self.energy = model, z, energy
        self.symbol, self.name, self.mass = symbol, name, mass
        self._tracks.clear()
        self._bg = None
        self.update()

    def set_zoom(self, on: bool) -> None:
        self.zoom = on
        self._bg = None
        self.update()

    def clear(self) -> None:
        self._flights.clear()
        self._flashes.clear()
        self._dots.clear()
        self._tracks.clear()
        self.update()

    def busy(self) -> bool:
        return bool(self._flights or self._flashes or self._tracks)

    def _restyle(self) -> None:
        t = th.current()
        self._chamber = QColor(CHAMBER_BG.get(t.name, "#0b0d12"))
        self._ink = QColor("#d9d2c6") if t.name == "pergamino" else QColor("#cfd6e4")
        self._ink_dim = QColor(self._ink)
        self._ink_dim.setAlpha(120)
        self._ring = QColor("#3e5a4c")
        self._alpha_spr = _sprite(ALPHA_COL, 9)
        self._flash_spr = _sprite(FLASH_COL, 16)
        self._font = QFont(self.font())
        self._font.setPixelSize(th.px(12))
        self._font_small = QFont(self.font())
        self._font_small.setPixelSize(th.px(10.5))
        self._bg = None

    def restyle(self) -> None:
        self._restyle()
        self.update()

    # ---------------------------------------------------------- geometría
    def resizeEvent(self, ev) -> None:
        w, h = self.width(), self.height()
        cx = w * 0.57
        cy = h * 0.5
        r = max(60.0, min(h * 0.42, (w - cx) - 28, cx - 150))
        sx = max(24.0, cx - r - 120)
        self._geo = (cx, cy, r, sx)
        self._bg = None
        # las marcas viejas quedan en coordenadas viejas: se descartan
        self._dots.clear()
        self._flashes.clear()
        super().resizeEvent(ev)

    def _zoom_scale(self) -> tuple[float, float]:
        """(extensión en fm, px por fm) del zoom al núcleo."""
        d5 = ru.closest_approach(self.z, 5.0)
        extent = max(3.6 * d5, 14 * ru.nuclear_radius(self.mass))
        return extent, min(self.width(), self.height()) * 0.46 / extent

    def _screen_point(self, angle: float) -> QPointF:
        cx, cy, r, _ = self._geo
        a = max(-math.radians(171), min(math.radians(171), angle))
        return QPointF(cx + r * math.cos(a), cy - r * math.sin(a))

    # ---------------------------------------------------------- disparos
    def add_shot(self, shot: ru.Shot) -> None:
        """Una α del experimento: vuela si hay lugar, si no solo destella en la pantalla."""
        angle = shot.theta * shot.side
        if not self.zoom and len(self._flights) < MAX_FLIGHT:
            self._flights.append(Flight(angle, self._rng.uniform(-4, 4), self.now))
        else:
            self._hit(angle)

    def _hit(self, angle: float) -> None:
        pt = self._screen_point(angle)
        if len(self._flashes) < MAX_FLASH:
            self._flashes.append((pt.x(), pt.y(), self.now))
        self._dots.append(pt)
        if len(self._dots) > MAX_DOTS:
            del self._dots[: len(self._dots) - MAX_DOTS]

    def add_zoom_track(self) -> None:
        """Una α para el zoom: b uniforme en todo el campo (se ven más rebotes que en la lámina)."""
        extent, _ = self._zoom_scale()
        b = self._rng.uniform(-0.92, 0.92) * extent
        if self.model == ru.THOMSON:
            shot = ru.shoot(ru.THOMSON, self.z, self.energy, self._rng)
            pts = ru.thomson_trajectory(b, shot.theta, 1 if b >= 0 else -1, extent, extent * 0.8)
        else:
            pts = ru.trajectory(b, self.z, self.energy, extent)
        self._tracks.append(Track(pts, self.now))

    # ---------------------------------------------------------- reloj
    def advance(self, now: float) -> None:
        self.now = now
        keep = []
        for f in self._flights:
            if now - f.t0 >= FLIGHT_S:
                self._hit(f.angle)
            else:
                keep.append(f)
        self._flights = keep
        if self._flashes and now - self._flashes[0][2] > FLASH_S:
            self._flashes = [fl for fl in self._flashes if now - fl[2] <= FLASH_S]
        if self._tracks and now - self._tracks[0].t0 > ZOOM_TRAVEL_S + ZOOM_FADE_S:
            self._tracks = [tr for tr in self._tracks if now - tr.t0 <= ZOOM_TRAVEL_S + ZOOM_FADE_S]
        self.update()

    # ---------------------------------------------------------- pintado
    def paintEvent(self, ev) -> None:
        if self._bg is None or self._bg.size() != self.size() * self.devicePixelRatioF():
            self._bg = self._paint_background()
        p = QPainter(self)
        p.drawPixmap(0, 0, self._bg)
        p.setRenderHint(QPainter.Antialiasing)
        if self.zoom:
            self._paint_tracks(p)
        else:
            self._paint_flights(p)
        p.end()

    def _paint_background(self) -> QPixmap:
        dpr = self.devicePixelRatioF()
        pm = QPixmap(self.size() * dpr)
        pm.setDevicePixelRatio(dpr)
        pm.fill(self._chamber)
        p = QPainter(pm)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        w, h = self.width(), self.height()
        # viñeta suave
        g = QRadialGradient(QPointF(w * 0.55, h * 0.5), max(w, h) * 0.7)
        g.setColorAt(0, QColor(255, 255, 255, 14))
        g.setColorAt(1, QColor(0, 0, 0, 60))
        p.fillRect(QRectF(0, 0, w, h), g)
        if self.zoom:
            self._bg_zoom(p)
        else:
            self._bg_apparatus(p)
        p.end()
        return pm

    def _label(self, p: QPainter, x: float, y: float, text: str, align=Qt.AlignCenter,
               small: bool = False, color: QColor | None = None) -> None:
        p.setFont(self._font_small if small else self._font)
        p.setPen(color or self._ink)
        p.drawText(QRectF(x - 300, y - 12, 600, 24), int(align | Qt.AlignVCenter) if align != Qt.AlignCenter
                   else int(Qt.AlignCenter), text)

    def _bg_apparatus(self, p: QPainter) -> None:
        cx, cy, r, sx = self._geo
        gap = math.radians(8)
        # pantalla de sulfuro de zinc: anillo con un hueco por donde entra el haz
        path = QPainterPath()
        rect = QRectF(cx - r, cy - r, 2 * r, 2 * r)
        start = math.degrees(math.pi + gap)
        span = 360 - 2 * math.degrees(gap)
        path.arcMoveTo(rect, start)
        path.arcTo(rect, start, span)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(self._ring, 9, Qt.SolidLine, Qt.FlatCap))
        p.drawPath(path)
        p.setPen(QPen(QColor(109, 255, 176, 40), 2))
        p.drawPath(path)
        # graduación cada 10°, rótulo cada 30°
        for deg in range(0, 171, 10):
            for sgn in ((1, -1) if deg else (1,)):
                a = math.radians(deg) * sgn
                c, s = math.cos(a), -math.sin(a)
                long_tick = deg % 30 == 0
                r0, r1 = r + 7, r + (15 if long_tick else 11)
                p.setPen(QPen(self._ink_dim, 1.3 if long_tick else 1))
                p.drawLine(QPointF(cx + r0 * c, cy + r0 * s), QPointF(cx + r1 * c, cy + r1 * s))
                if long_tick and sgn == 1:
                    rl = r + 30
                    self._label(p, cx + rl * c, cy + rl * s, f"{deg}°", small=True, color=self._ink_dim)
        # guía punteada del haz sin desviar
        p.setPen(QPen(QColor(255, 138, 61, 45), 1, Qt.DashLine))
        p.drawLine(QPointF(sx + 46, cy), QPointF(cx + r - 6, cy))
        # fuente: bloque de plomo con un canal
        box = QRectF(sx, cy - 26, 48, 52)
        p.setPen(QPen(QColor("#5d6470"), 1.2))
        p.setBrush(QColor("#3a3f48"))
        p.drawRoundedRect(box, 5, 5)
        p.setBrush(self._chamber)
        p.setPen(Qt.NoPen)
        p.drawRect(QRectF(sx + 20, cy - 3, 28, 6))
        p.setBrush(QColor(ALPHA_COL.red(), ALPHA_COL.green(), ALPHA_COL.blue(), 200))
        p.drawEllipse(QPointF(sx + 16, cy), 4, 4)
        self._label(p, sx + 24, cy + 44, "Fuente de α", small=True)
        self._label(p, sx + 24, cy + 60, "(en plomo)", small=True, color=self._ink_dim)
        # lámina
        p.setPen(Qt.NoPen)
        p.setBrush(FOIL_COL)
        p.drawRoundedRect(QRectF(cx - 2, cy - r * 0.34, 4, r * 0.68), 2, 2)
        p.setBrush(QColor(255, 255, 255, 50))
        p.drawRect(QRectF(cx - 2, cy - r * 0.34, 1.2, r * 0.68))
        self._label(p, cx, cy - r * 0.34 - 14, f"Lámina de {self.name} ({self.symbol})", small=True)
        self._label(p, cx, cy + r + 44, "Pantalla de sulfuro de zinc: cada α que pega hace un destello",
                    small=True, color=self._ink_dim)

    def _bg_zoom(self, p: QPainter) -> None:
        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        extent, k = self._zoom_scale()
        if self.model == ru.THOMSON:
            ar = extent * 0.8 * k
            g = QRadialGradient(QPointF(cx, cy), ar)
            g.setColorAt(0, QColor(229, 87, 74, 70))
            g.setColorAt(0.85, QColor(229, 87, 74, 40))
            g.setColorAt(1, QColor(229, 87, 74, 0))
            p.setPen(QPen(QColor(229, 87, 74, 90), 1, Qt.DashLine))
            p.setBrush(g)
            p.drawEllipse(QPointF(cx, cy), ar, ar)
            rng = random.Random(self.z)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#7fb2ff"))
            for _ in range(min(40, max(6, self.z // 2))):
                a, rr = rng.uniform(0, math.tau), ar * math.sqrt(rng.random()) * 0.92
                p.drawEllipse(QPointF(cx + rr * math.cos(a), cy + rr * math.sin(a)), 2.6, 2.6)
            self._label(p, cx, h - 22,
                        "Átomo de Thomson: carga positiva repartida, con electrones como pasas en un pudín",
                        small=True)
            return
        # Rutherford: círculo de máximo acercamiento y núcleo a escala
        d = ru.closest_approach(self.z, self.energy)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 138, 61, 70), 1, Qt.DashLine))
        p.drawEllipse(QPointF(cx, cy), d * k, d * k)
        self._label(p, cx, cy - d * k - 12, f"d = {fmt(d, 1)} fm (máximo acercamiento de frente)", small=True,
                    color=self._ink_dim)
        rn = max(3.0, ru.nuclear_radius(self.mass) * k)
        g = QRadialGradient(QPointF(cx - rn * 0.3, cy - rn * 0.3), rn * 1.4)
        g.setColorAt(0, NUCLEUS_COL.lighter(150))
        g.setColorAt(1, NUCLEUS_COL.darker(130))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPointF(cx, cy), rn, rn)
        self._label(p, cx, cy + max(rn, 8) + 14, f"Núcleo de {self.symbol} (+{self.z})", small=True)
        # escala
        step = 10 ** math.floor(math.log10(extent / 3))
        for m in (5, 2, 1):
            if m * step * k < w * 0.22:
                step *= m
                break
        x0, y0 = 24, h - 30
        p.setPen(QPen(self._ink, 2))
        p.drawLine(QPointF(x0, y0), QPointF(x0 + step * k, y0))
        p.drawLine(QPointF(x0, y0 - 4), QPointF(x0, y0 + 4))
        p.drawLine(QPointF(x0 + step * k, y0 - 4), QPointF(x0 + step * k, y0 + 4))
        p.setFont(self._font_small)
        p.drawText(QPointF(x0, y0 - 9), f"{fmt(step, None)} fm  (1 fm = 10⁻¹⁵ m)")

    def _apparatus_pos(self, f: Flight, s: float) -> QPointF:
        """Posición a una fracción s (0..1) del vuelo: fuente → lámina (curva) → pantalla."""
        cx, cy, r, sx = self._geo
        y = cy + f.jit
        rc = min(26.0, r * 0.18)
        x0 = sx + 46
        l1 = (cx - rc) - x0
        l2 = 2 * rc
        l3 = r - rc
        d = s * (l1 + l2 + l3)
        ca, sa = math.cos(f.angle), -math.sin(f.angle)
        if d <= l1:
            return QPointF(x0 + d, y)
        if d <= l1 + l2:
            u = (d - l1) / l2
            p0x, p2x, p2y = cx - rc, cx + rc * ca, y + rc * sa
            a, b, c = (1 - u) ** 2, 2 * (1 - u) * u, u * u
            return QPointF(a * p0x + b * cx + c * p2x, a * y + b * y + c * p2y)
        e = d - l1 - l2 + rc
        return QPointF(cx + e * ca, y + e * sa)

    def _paint_flights(self, p: QPainter) -> None:
        # marcas que quedaron en la pantalla
        if self._dots:
            p.setPen(QPen(QColor(109, 255, 176, 70), 2.2, Qt.SolidLine, Qt.RoundCap))
            p.drawPoints(QPolygonF(self._dots))
        now = self.now
        trail = QPen(ALPHA_COL, 1.6, Qt.SolidLine, Qt.RoundCap)
        hs = self._alpha_spr.width() / 2
        for f in self._flights:
            s = (now - f.t0) / FLIGHT_S
            prev = self._apparatus_pos(f, s)
            for i in range(1, 7):
                q = self._apparatus_pos(f, max(0.0, s - i * 0.018))
                c = QColor(ALPHA_COL)
                c.setAlpha(int(170 * (1 - i / 7)))
                trail.setColor(c)
                p.setPen(trail)
                p.drawLine(prev, q)
                prev = q
            head = self._apparatus_pos(f, s)
            p.drawPixmap(QPointF(head.x() - hs, head.y() - hs), self._alpha_spr)
        fs = self._flash_spr.width() / 2
        for x, y, t0 in self._flashes:
            k = 1 - (now - t0) / FLASH_S
            if k > 0:
                p.setOpacity(k * k)
                p.drawPixmap(QPointF(x - fs, y - fs), self._flash_spr)
        p.setOpacity(1)

    def _paint_tracks(self, p: QPainter) -> None:
        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        _, k = self._zoom_scale()
        now = self.now
        hs = self._alpha_spr.width() / 2
        for tr in self._tracks:
            age = now - tr.t0
            frac = min(1.0, age / ZOOM_TRAVEL_S)
            n = max(2, int(frac * (len(tr.pts) - 1)) + 1)
            poly = QPolygonF([QPointF(cx + x * k, cy - y * k) for x, y in tr.pts[:n]])
            fade = 1.0 if age <= ZOOM_TRAVEL_S else max(0.0, 1 - (age - ZOOM_TRAVEL_S) / ZOOM_FADE_S)
            c = QColor(ALPHA_COL)
            c.setAlphaF(0.75 * fade)
            p.setPen(QPen(c, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolyline(poly)
            if frac < 1:
                head = poly[poly.size() - 1]
                p.drawPixmap(QPointF(head.x() - hs, head.y() - hs), self._alpha_spr)


# ====================================================================== histograma
class HistogramView(QWidget):
    """Conteos por ángulo (barras, escala logarítmica) y las curvas teóricas de los dos modelos."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(230)
        self.tally: ru.Tally | None = None
        self.model = ru.RUTHERFORD
        self.z = 79
        self.energy = 7.7
        self._restyle()

    def set_data(self, tally: ru.Tally, model: str, z: int, energy: float) -> None:
        self.tally, self.model, self.z, self.energy = tally, model, z, energy
        self.update()

    def _restyle(self) -> None:
        t = th.current()
        self._t = t
        self._font = QFont(self.font())
        self._font.setPixelSize(th.px(10.5))
        self._bar = QColor(t.accent)
        self._bar_fill = QColor(t.accent)
        self._bar_fill.setAlpha(110)

    def restyle(self) -> None:
        self._restyle()
        self.update()

    def paintEvent(self, ev) -> None:
        t = self._t
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        p.setFont(self._font)
        fm = QFontMetricsF(self._font)
        w, h = self.width(), self.height()
        left, right, top, bottom = fm.horizontalAdvance("100.000") + 10, fm.horizontalAdvance("180°") / 2 + 4, fm.height() * 2.6, fm.height() + 12
        plot = QRectF(left, top, w - left - right, h - top - bottom)
        tally = self.tally
        n = tally.n if tally else 0
        edges = tally.edges if tally else ru.EDGES_DEG
        counts = tally.counts if tally else [0] * (len(edges) - 1)
        nt = max(n, 1)
        theo_r = ru.expected_counts(edges, nt, ru.RUTHERFORD, self.z, self.energy)
        theo_t = ru.expected_counts(edges, nt, ru.THOMSON, self.z, self.energy)
        top_val = max([1.0, *counts, *theo_r, *theo_t])
        lo = 0.5
        ymax = 10 ** math.ceil(math.log10(top_val * 1.5))

        def ypos(v: float) -> float:
            v = max(v, lo)
            return plot.bottom() - (math.log10(v / lo) / math.log10(ymax / lo)) * plot.height()

        def xpos(deg: float) -> float:
            return plot.left() + deg / 180 * plot.width()

        # grilla
        grid = QColor(t.border)
        p.setPen(QPen(grid, 1))
        dec = 1
        while dec <= ymax:
            y = ypos(dec)
            p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            p.setPen(QColor(t.text_faint))
            p.drawText(QRectF(0, y - 8, left - 6, 16), int(Qt.AlignRight | Qt.AlignVCenter), fmt(dec))
            p.setPen(QPen(grid, 1))
            dec *= 10
        p.setPen(QColor(t.text_faint))
        for deg in range(0, 181, 30):
            x = xpos(deg)
            p.drawText(QRectF(x - 20, plot.bottom() + 4, 40, fm.height()), int(Qt.AlignHCenter), f"{deg}°")
        p.setPen(QPen(QColor(t.text_muted), 1))
        p.drawLine(QPointF(xpos(90), plot.top()), QPointF(xpos(90), plot.bottom()))
        # barras
        p.setPen(QPen(self._bar, 1))
        p.setBrush(self._bar_fill)
        for i, c in enumerate(counts):
            if c <= 0:
                continue
            x0, x1 = xpos(edges[i]) + 0.5, xpos(edges[i + 1]) - 0.5
            p.drawRect(QRectF(x0, ypos(c), x1 - x0, plot.bottom() - ypos(c)))
        # curvas teóricas (al centro de cada intervalo)
        for theo, color, style in ((theo_r, QColor(t.text), Qt.SolidLine),
                                   (theo_t, QColor(t.text_muted), Qt.DashLine)):
            pts = [QPointF(xpos((edges[i] + edges[i + 1]) / 2), ypos(v)) for i, v in enumerate(theo) if v >= lo]
            if pts:
                p.setPen(QPen(color, 1.8, style, Qt.RoundCap, Qt.RoundJoin))
                p.setBrush(Qt.NoBrush)
                p.drawPolyline(QPolygonF(pts))
                p.setPen(Qt.NoPen)
                p.setBrush(color)
                for q in pts:
                    p.drawEllipse(q, 2.4, 2.4)
        # leyenda
        y = 2
        p.setPen(Qt.NoPen)
        p.setBrush(self._bar_fill)
        p.drawRect(QRectF(left, y + 4, 12, 10))
        p.setPen(QColor(t.text))
        x = left + 17
        label = "Conteos" if n else "Conteos (todavía nada: disparale al blanco)"
        p.drawText(QPointF(x, y + fm.ascent() + 1), label)
        y2 = y + fm.height() + 2
        x = left
        for name, color, style in (("Teoría de Rutherford ∝ 1/sin⁴(θ/2)", QColor(t.text), Qt.SolidLine),
                                   ("Thomson", QColor(t.text_muted), Qt.DashLine)):
            p.setPen(QPen(color, 1.8, style))
            p.drawLine(QPointF(x, y2 + fm.height() / 2), QPointF(x + 16, y2 + fm.height() / 2))
            p.setPen(QColor(t.text_muted))
            p.drawText(QPointF(x + 21, y2 + fm.ascent()), name)
            x += 21 + fm.horizontalAdvance(name) + 14
        p.end()


# ====================================================================== panel
class RutherfordPanel(QWidget):
    """Pestaña «Rutherford»: el experimento de la lámina de oro, animado y con estadística."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("RutherfordPanel")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.tally = ru.Tally()
        self.model = ru.RUTHERFORD
        self.z = 79
        self.energy = 7.7
        self.running = False
        self._rng = random.Random()
        self._acc = 0.0
        self._zoom_acc = 0.0
        self._last = 0.0
        self._ui_due = 0.0
        self._clock = QElapsedTimer()
        self._clock.start()
        self._timer = QTimer(self, interval=16, timeout=self._tick)
        self._timer.setTimerType(Qt.PreciseTimer)

        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)

        # ---- izquierda: cámara + controles
        left = QFrame()
        left.setObjectName("RuBench")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(10, 10, 10, 10)
        ll.setSpacing(8)
        self.view = ChamberView()
        ll.addWidget(self.view, 1)

        row = QHBoxLayout()
        row.setSpacing(8)
        cap = QLabel("Modelo")
        cap.setObjectName("Muted")
        row.addWidget(cap)
        self.model_group = QButtonGroup(self)
        for key, text, tip in ((ru.RUTHERFORD, "Rutherford", "Toda la carga positiva en un núcleo chiquito"),
                               (ru.THOMSON, "Thomson", "«Pudín de pasas»: carga positiva repartida en todo el átomo")):
            b = QPushButton(text)
            b.setObjectName("RuSeg")
            b.setCheckable(True)
            b.setToolTip(tip)
            b.setProperty("model", key)
            b.setChecked(key == self.model)
            self.model_group.addButton(b)
            row.addWidget(b)
        self.model_group.buttonClicked.connect(lambda b: self._set_model(b.property("model")))
        row.addSpacing(12)
        cap = QLabel("Lámina")
        cap.setObjectName("Muted")
        row.addWidget(cap)
        self.element = QComboBox()
        self.element.setEditable(True)
        self.element.setInsertPolicy(QComboBox.NoInsert)
        for e in repo.load():
            self.element.addItem(f"{e['name']} ({e['symbol']}) · Z = {e['z']}", e["z"])
        self.element.setCurrentIndex(self.z - 1)
        comp = self.element.completer()
        comp.setFilterMode(Qt.MatchContains)
        comp.setCompletionMode(QCompleter.PopupCompletion)
        self.element.setMinimumWidth(th.px(165))
        self.element.setToolTip("El metal de la lámina: cuanto más carga tiene el núcleo, más desvía")
        self.element.currentIndexChanged.connect(self._on_element)
        row.addWidget(self.element)
        row.addSpacing(12)
        cap = QLabel("Energía α")
        cap.setObjectName("Muted")
        row.addWidget(cap)
        self.energy_box = QDoubleSpinBox()
        self.energy_box.setLocale(AR)
        self.energy_box.setRange(1.0, 30.0)
        self.energy_box.setDecimals(1)
        self.energy_box.setSingleStep(0.5)
        self.energy_box.setSuffix(" MeV")
        self.energy_box.setValue(self.energy)
        self.energy_box.setKeyboardTracking(False)
        self.energy_box.setToolTip("Energía de las partículas α: más rápidas, se desvían menos")
        self.energy_box.valueChanged.connect(self._on_energy)
        row.addWidget(self._stepper(self.energy_box))
        for v, tip in ENERGY_PRESETS:
            b = QPushButton(fmt(v, 1))
            b.setObjectName("RuPreset")
            b.setToolTip(f"{tip}: {fmt(v, 1)} MeV")
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _c=False, v=v: self.energy_box.setValue(v))
            row.addWidget(b)
        row.addStretch(1)
        ll.addLayout(row)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.play = QPushButton()
        self.play.setObjectName("Primary")
        self.play.setMinimumWidth(th.px(120))
        self.play.setToolTip("Disparar o pausar (Espacio)")
        self.play.clicked.connect(self.toggle)
        row.addWidget(self.play)
        cap = QLabel("Ritmo")
        cap.setObjectName("Muted")
        row.addWidget(cap)
        self.rate = QSlider(Qt.Horizontal)
        self.rate.setRange(1, 300)
        self.rate.setValue(40)
        self.rate.setMinimumWidth(th.px(140))
        self.rate.setToolTip("Partículas α por segundo")
        self.rate_label = QLabel()
        self.rate_label.setMinimumWidth(th.px(64))
        self.rate.valueChanged.connect(self._on_rate)
        row.addWidget(self.rate)
        row.addWidget(self.rate_label)
        burst = QPushButton(f"Ráfaga de {fmt(BURST)}")
        burst.setToolTip("Suma de una vez muchas α al conteo, para ver los rebotes raros")
        burst.clicked.connect(self.burst)
        row.addWidget(burst)
        clear = QPushButton("Limpiar")
        clear.setToolTip("Borra la pantalla y vuelve a empezar la cuenta")
        clear.clicked.connect(self.clear)
        row.addWidget(clear)
        row.addStretch(1)
        self.zoom = QPushButton("Zoom al núcleo")
        self.zoom.setObjectName("RuSeg")
        self.zoom.setCheckable(True)
        self.zoom.setToolTip("Mirá de cerca cómo se curvan las α al pasar junto al núcleo (Z)")
        self.zoom.toggled.connect(self._on_zoom)
        row.addWidget(self.zoom)
        ll.addLayout(row)
        root.addWidget(left, 1)

        # ---- derecha: histograma, contadores y la historia
        side = QFrame()
        side.setObjectName("RuSide")
        sl = QVBoxLayout(side)
        sl.setContentsMargins(14, 12, 14, 12)
        sl.setSpacing(8)
        cap = QLabel("CONTEOS POR ÁNGULO")
        cap.setObjectName("RuCaption")
        sl.addWidget(cap)
        self.hist = HistogramView()
        sl.addWidget(self.hist, 3)
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(3)
        self._counters: dict[str, QLabel] = {}
        for i, (key, text) in enumerate((("n", "Disparadas"), ("straight", "Casi derecho (menos de 10°)"),
                                         ("over10", "Desviadas más de 10°"), ("over90", "Rebotaron más de 90°"),
                                         ("theory", "La teoría dice"), ("max", "Mayor desvío"))):
            name = QLabel(text)
            name.setObjectName("Muted")
            val = QLabel("—")
            val.setObjectName("RuValue")
            val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            grid.addWidget(name, i, 0)
            grid.addWidget(val, i, 1)
            self._counters[key] = val
        sl.addLayout(grid)
        self.note = QLabel()
        self.note.setObjectName("RuNote")
        self.note.setWordWrap(True)
        sl.addWidget(self.note)
        line = QFrame()
        line.setObjectName("RuLine")
        line.setFixedHeight(1)
        sl.addWidget(line)
        cap = QLabel("QUÉ DESCUBRIÓ RUTHERFORD")
        cap.setObjectName("RuCaption")
        sl.addWidget(cap)
        story = QLabel(
            "Entre 1909 y 1911, en Mánchester, <b>Hans Geiger</b> y <b>Ernest Marsden</b> dispararon partículas α "
            "contra una lámina de oro finísima y contaron a oscuras, con un microscopio, los destellos en una "
            "pantalla de sulfuro de zinc. Casi todas pasaban derecho, pero alrededor de <b>1 de cada 8.000 "
            "rebotaba</b>. Con el átomo de Thomson eso era imposible: «como disparar un proyectil de 15 pulgadas "
            "a un papel de seda y que vuelva», dijo <b>Ernest Rutherford</b>. En 1911 lo explicó: casi toda la "
            "masa y la carga positiva del átomo están en un <b>núcleo</b> diminuto, y el resto es casi vacío.")
        story.setObjectName("RuStory")
        story.setWordWrap(True)
        story.setTextFormat(Qt.RichText)
        sl.addWidget(story)
        sl.addStretch(1)
        # la historia es larga: si no entra a lo alto se desplaza sola y los botones quedan siempre a la vista
        scroll = QScrollArea()
        scroll.setObjectName("RuScroll")
        scroll.setWidget(side)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.viewport().setAutoFillBackground(False)
        scroll.setFixedWidth(th.px(372))
        root.addWidget(scroll)

        QShortcut(QKeySequence(Qt.Key_Space), self, activated=self.toggle)
        QShortcut(QKeySequence(Qt.Key_Z), self, activated=self.zoom.toggle)
        th.manager().changed.connect(self._restyle)
        self._restyle()
        self._on_rate(self.rate.value())
        self._apply_physics(reset=False)
        self._update_play()

    # ------------------------------------------------------------ estilo
    def _stepper(self, spin: QDoubleSpinBox) -> QWidget:
        spin.setButtonSymbols(QDoubleSpinBox.NoButtons)
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        for text, step in (("−", -1), ("+", 1)):
            b = QToolButton()
            b.setObjectName("RuStep")
            b.setText(text)
            b.setFocusPolicy(Qt.NoFocus)
            b.setAutoRepeat(True)
            b.clicked.connect(lambda _c=False, k=step: spin.stepBy(k))
            lay.addWidget(b)
            if step < 0:
                lay.addWidget(spin)
        return w

    def _restyle(self, *_a) -> None:
        t = th.current()
        self.setStyleSheet(th.qss(f"""
QWidget#RutherfordPanel {{ background: {t.surface}; }}
QFrame#RuBench, QFrame#RuSide {{ background: {t.surface}; border: 1px solid {t.border}; border-radius: 12px; }}
QLabel#RuCaption {{ color: {t.accent}; font-weight: 700; font-size: 9pt; letter-spacing: 1.5px; }}
QLabel#RuValue {{ color: {t.text}; font-weight: 700; }}
QLabel#RuNote {{ color: {t.text_muted}; font-size: 9.5pt; }}
QLabel#RuStory {{ color: {t.text}; }}
QScrollArea#RuScroll {{ background: transparent; }}
QFrame#RuLine {{ background: {t.border}; border: none; }}
QPushButton#RuSeg:checked {{ background: {t.accent}; color: {t.accent_text}; border-color: {t.accent}; }}
QPushButton#RuPreset {{ padding: 3px 8px; }}
QToolButton#RuStep {{ padding: 0; min-width: 22px; max-width: 22px; min-height: 22px; font-weight: 700; }}
QDoubleSpinBox {{ min-width: 92px; }}
"""))
        self.view.restyle()
        self.hist.restyle()

    # ------------------------------------------------------------ parámetros
    def _element(self) -> dict:
        return repo.by_z(self.z)

    def _apply_physics(self, reset: bool = True) -> None:
        e = self._element()
        mass = float(e.get("atomic_weight") or 2.5 * self.z)
        self.view.set_physics(self.model, self.z, self.energy, e["symbol"], e["name"].lower(), mass)
        if reset:
            self.tally.reset()
        self._refresh_stats()
        self._note()

    def _set_model(self, model: str) -> None:
        if model != self.model:
            self.model = model
            self._apply_physics()

    def _on_element(self, idx: int) -> None:
        z = self.element.itemData(idx)
        if isinstance(z, int) and z != self.z:
            self.z = z
            self._apply_physics()

    def _on_energy(self, v: float) -> None:
        if abs(v - self.energy) > 1e-9:
            self.energy = v
            self._apply_physics()

    def _on_rate(self, v: int) -> None:
        self.rate_label.setText(f"{fmt(v)} α/s")

    def _on_zoom(self, on: bool) -> None:
        self.view.set_zoom(on)
        if on and self.running:
            self.view.add_zoom_track()
        self._wake()

    def _note(self) -> None:
        e = self._element()
        d = ru.closest_approach(self.z, self.energy)
        rn = ru.nuclear_radius(float(e.get("atomic_weight") or 2.5 * self.z)) + ru.nuclear_radius(4)
        if self.model == ru.THOMSON:
            text = ("Con el modelo de Thomson ninguna α encuentra una fuerza grande: se desvían apenas un grado "
                    "y nunca vuelven. Así esperaban que saliera el experimento.")
        elif d < rn:
            text = (f"A {fmt(self.energy, 1)} MeV la α llega a {fmt(d, 1)} fm, menos que la suma de los radios "
                    f"({fmt(rn, 1)} fm): toca el núcleo y la fuerza nuclear hace fallar la fórmula de Rutherford. "
                    "Así se midió por primera vez el tamaño del núcleo.")
        else:
            text = (f"Acá el haz apunta cerca de los núcleos (hasta {fmt(ru.B_MAX)} fm) para ver más rebotes; "
                    f"en la lámina real fue 1 de cada {fmt(ru.REAL_GOLD_RATIO)}. La α más cercana se queda a "
                    f"{fmt(d, 1)} fm del núcleo.")
        self.note.setText(text)

    # ------------------------------------------------------------ acciones
    def toggle(self) -> None:
        self.running = not self.running
        if self.running and self.zoom.isChecked():
            self.view.add_zoom_track()
        self._update_play()
        self._wake()

    def _update_play(self) -> None:
        self.play.setText("Pausar" if self.running else "Disparar")

    def clear(self) -> None:
        self.tally.reset()
        self.view.clear()
        self._refresh_stats()

    def burst(self) -> None:
        shots = ru.shoot_many(BURST, self.model, self.z, self.energy)
        show = 0
        for s in shots:
            self.tally.add(s)
            # destellos: todos los grandes y una muestra de los chicos
            if s.theta_deg > 20 or show < 120 and self._rng.random() < 0.02:
                show += s.theta_deg <= 20
                self.view._hit(s.theta * s.side)
        self._refresh_stats()
        self._wake()

    def _wake(self) -> None:
        if not self._timer.isActive() and self.isVisible():
            self._last = self._clock.elapsed() / 1000
            self._timer.start()
        self.view.update()

    # ------------------------------------------------------------ reloj
    def _tick(self) -> None:
        now = self._clock.elapsed() / 1000
        dt = min(0.1, now - self._last)
        self._last = now
        fired = False
        if self.running:
            self._acc += self.rate.value() * dt
            n = min(int(self._acc), 600)
            self._acc -= int(self._acc)
            if n:
                for s in (ru.shoot(self.model, self.z, self.energy, self._rng) for _ in range(n)):
                    self.tally.add(s)
                    self.view.add_shot(s)
                fired = True
            if self.view.zoom:
                self._zoom_acc += min(self.rate.value(), ZOOM_RATE) * dt
                while self._zoom_acc >= 1:
                    self._zoom_acc -= 1
                    self.view.add_zoom_track()
        self.view.now = now
        self.view.advance(now)
        if fired and now >= self._ui_due:     # los textos y el histograma, a ~8 Hz
            self._ui_due = now + 0.12
            self._refresh_stats()
        if not self.running and not self.view.busy():
            self._timer.stop()
            self._refresh_stats()

    def _refresh_stats(self) -> None:
        t = self.tally
        c = self._counters
        c["n"].setText(fmt(t.n))
        c["straight"].setText(f"{fmt(t.n - t.over10)}" + (f" · {fmt(100 * (t.n - t.over10) / t.n, 1)} %" if t.n else ""))
        c["over10"].setText(fmt(t.over10))
        one = t.one_in(t.over90)
        c["over90"].setText(f"{fmt(t.over90)} · 1 de cada {fmt(one)}" if one else
                            ("ninguna todavía" if t.n else "—"))
        frac = ru.fraction_beyond(math.pi / 2, self.model, self.z, self.energy)
        c["theory"].setText(f"1 de cada {fmt(1 / frac)} rebota" if frac > 1e-9 else "ninguna rebota")
        c["max"].setText(f"{fmt(t.max_deg, 1)}°" if t.n else "—")
        self.hist.set_data(t, self.model, self.z, self.energy)

    # ------------------------------------------------------------ visibilidad
    def showEvent(self, ev) -> None:
        super().showEvent(ev)
        if self.running or self.view.busy():
            self._wake()

    def hideEvent(self, ev) -> None:
        self._timer.stop()        # en otra pestaña no gasta nada
        super().hideEvent(ev)


# ====================================================================== suelto
def _main() -> None:
    import os
    import sys

    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv)
    f = QFont("Segoe UI")
    f.setPointSizeF(10 * th.text_scale())
    app.setFont(f)
    args = sys.argv[1:]
    theme = next((a for a in args if a in th.THEMES), "pergamino")
    th.manager().set_theme(theme)
    app.setStyleSheet(th.stylesheet(th.current()))
    w = RutherfordPanel()
    w.setWindowTitle("Rutherford · Mendeleev")
    w.resize(1400, 820)
    w.show()
    if "--captura" in args:
        out = args[args.index("--captura") + 1]
        os.makedirs(out, exist_ok=True)
        w.toggle()
        w.burst()

        def snap_apparatus() -> None:
            w.grab().save(os.path.join(out, "rutherford.png"))
            w.zoom.setChecked(True)
            for _ in range(5):
                w.view.add_zoom_track()
            QTimer.singleShot(1800, snap_zoom)

        def snap_zoom() -> None:
            w.grab().save(os.path.join(out, "rutherford_zoom.png"))
            app.quit()

        QTimer.singleShot(1200, snap_apparatus)
    sys.exit(app.exec())


if __name__ == "__main__":
    _main()
