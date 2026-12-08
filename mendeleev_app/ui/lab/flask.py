"""El matraz del laboratorio, pintado con QPainter, con las animaciones de cada reacción.

Antes de mezclar muestra lo que hay adentro (líquidos, granos sólidos, gases como bruma).
Al mezclar: medio segundo de remolino y después el efecto según la reacción (llama, burbujas,
explosión, precipitado…), mientras el contenido cambia al color del producto.
Sin amarillo: llamas en naranja, ámbar oscuro o rojo.
"""
from __future__ import annotations

import math
import random

from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

from .. import theme as th

STIR_MS = 550
EFFECT_MS = {"lento": 3400, "explosion": 2600, "espuma": 3000, "nada": 1200}
DEFAULT_MS = 2600


class Item:
    """Un reactivo dentro del matraz."""

    __slots__ = ("color", "state", "label")

    def __init__(self, color: QColor, state: str, label: str) -> None:
        self.color = QColor(color)
        self.state = state          # "liquid" | "solid" | "gas"
        self.label = label


def state_of(text: str) -> str:
    t = (text or "").lower()
    if "gas" in t:
        return "gas"
    if "líquid" in t or "soluci" in t or "liquid" in t:
        return "liquid"
    return "solid"


class FlaskView(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(300, 330)
        self._items: list[Item] = []
        self._label = ""
        self._parts: list[list] = []
        self._timer = QTimer(self, interval=16, timeout=self._tick)
        self._clock = QElapsedTimer()
        self._anim: str | None = None
        self._effect_ms = DEFAULT_MS
        self._fx = QColor("#e8742a")
        self._final: QColor | None = None
        self._final_state = "solid"
        self._done = False
        self._fizzle = False
        self._seed = random.Random(7)
        self._grains = self._make_grains()

    # ----------------------------------------------------------- estado
    def set_items(self, items: list[Item], label: str) -> None:
        self._timer.stop()
        self._items = list(items)
        self._label = label
        self._anim = None
        self._done = False
        self._parts.clear()
        self._grains = self._make_grains()
        self.update()

    def play(self, anim: str, fx: str, final: str | None, final_state: str, label: str, *, fizzle: bool) -> None:
        """Arranca la animación. `fizzle`: no pasa nada (falta una condición o no reaccionan)."""
        self._anim = "nada" if fizzle else anim
        self._fizzle = fizzle
        self._fx = QColor(fx or "#e8742a")
        self._final = QColor(final) if final else None
        self._final_state = final_state
        self._result_label = label
        self._effect_ms = EFFECT_MS.get(self._anim, DEFAULT_MS)
        self._parts.clear()
        self._done = False
        self._clock.start()
        self._timer.start()

    def is_playing(self) -> bool:
        return self._timer.isActive()

    # ----------------------------------------------------------- geometría
    def _geo(self) -> tuple[QPointF, float, QRectF]:
        w, h = self.width(), self.height()
        # alto total = margen para llamas (0,7 r) + cuello (0,85 r) + bulbo (2 r) + sombra
        r = max(40.0, min(w * 0.32, (h - 26) / 3.55))
        c = QPointF(w / 2, h - r - 18)
        neck_w = r * 0.46
        top = c.y() - r - r * 0.85
        neck = QRectF(c.x() - neck_w / 2, top, neck_w, c.y() - top - r * 0.6)
        return c, r, neck

    def _flask_path(self) -> QPainterPath:
        c, r, neck = self._geo()
        p = QPainterPath()
        p.addEllipse(c, r, r)
        p.addRect(neck)
        return p.simplified()

    def _make_grains(self) -> list[tuple[float, float, float]]:
        rnd = random.Random(len(self._items) * 13 + 5)
        return [(rnd.uniform(-0.75, 0.75), rnd.uniform(0.55, 0.95), rnd.uniform(0.05, 0.10)) for _ in range(26)]

    # ----------------------------------------------------------- animación
    def _progress(self) -> tuple[str, float]:
        ms = self._clock.elapsed()
        if ms < STIR_MS:
            return "stir", ms / STIR_MS
        p = (ms - STIR_MS) / self._effect_ms
        return ("effect", p) if p < 1 else ("done", 1.0)

    def _tick(self) -> None:
        phase, p = self._progress()
        if phase == "effect":
            self._spawn(p)
        alive = []
        for part in self._parts:
            part[0] += part[2]
            part[1] += part[3]
            part[3] += part[8]          # gravedad (o empuje)
            part[4] -= 1
            if part[4] > 0:
                alive.append(part)
        self._parts = alive
        if phase == "done" and not self._parts:
            self._timer.stop()
            self._done = True
            self._label = self._result_label
        self.update()

    def _spawn(self, p: float) -> None:
        c, r, neck = self._geo()
        mouth = QPointF(c.x(), neck.top())
        rnd = self._seed
        a = self._anim

        def add(x, y, vx, vy, life, size, color, kind, g=0.0):
            self._parts.append([x, y, vx, vy, life, life, size, QColor(color), g, kind])

        if a in ("burbujas", "espuma", "disolucion", "color", "lento"):
            n = {"burbujas": 3, "espuma": 4, "disolucion": 1, "color": 1, "lento": 1}[a]
            for _ in range(n if rnd.random() < 0.9 else 0):
                x = c.x() + rnd.uniform(-0.7, 0.7) * r
                add(x, c.y() + r * rnd.uniform(0.5, 0.85), rnd.uniform(-0.2, 0.2), -rnd.uniform(1.0, 2.4),
                    int(r * 0.9 / 1.6), rnd.uniform(2.5, 6.5), "#ffffff", "bubble", -0.01)
        if a == "espuma":
            if rnd.random() < 0.8:
                add(mouth.x() + rnd.uniform(-1, 1) * neck.width() * 0.4, mouth.y() + 6, rnd.uniform(-1.6, 1.6),
                    -rnd.uniform(1.0, 3.0), rnd.randint(40, 70), rnd.uniform(8, 15), self._fx, "foam", 0.12)
        if a == "llama" or (a == "explosion" and p > 0.12):
            k = 4 if a == "llama" else 2
            for _ in range(k):
                add(mouth.x() + rnd.uniform(-0.4, 0.4) * neck.width(), mouth.y(), rnd.uniform(-0.7, 0.7),
                    -rnd.uniform(1.6, 3.6), rnd.randint(24, 46), rnd.uniform(7, 15), self._fx, "flame", -0.02)
        if a == "explosion" and p < 0.06:
            for _ in range(14):
                ang = rnd.uniform(0, 2 * math.pi)
                v = rnd.uniform(4, 10)
                add(c.x(), c.y() - r * 0.2, math.cos(ang) * v, math.sin(ang) * v, rnd.randint(20, 40),
                    rnd.uniform(3, 6), "#ffd9bd", "spark", 0.15)
        if a in ("humo", "explosion") and rnd.random() < (0.35 if a == "humo" else 0.15):
            col = self._fx if a == "humo" else QColor("#8a8580")
            add(mouth.x() + rnd.uniform(-0.3, 0.3) * neck.width(), mouth.y(), rnd.uniform(-0.5, 0.5),
                -rnd.uniform(0.6, 1.4), rnd.randint(60, 90), rnd.uniform(10, 18), col, "smoke", -0.004)
        if a in ("chispas", "brillo") and rnd.random() < (0.9 if a == "chispas" else 0.25):
            for _ in range(3 if a == "chispas" else 1):
                ang = rnd.uniform(-math.pi * 0.85, -math.pi * 0.15)
                v = rnd.uniform(2.5, 6)
                add(mouth.x(), mouth.y() + 4, math.cos(ang) * v, math.sin(ang) * v, rnd.randint(25, 45),
                    rnd.uniform(1.5, 3), "#ffcfa8" if a == "brillo" else self._fx, "spark", 0.16)
        if a == "precipitado" and rnd.random() < 0.7:
            for _ in range(2):
                add(c.x() + rnd.uniform(-0.65, 0.65) * r, c.y() - r * rnd.uniform(0.05, 0.4), 0,
                    rnd.uniform(0.3, 0.9), int(r / 0.6), rnd.uniform(2, 3.5), self._fx, "grain", 0.0)

    # ----------------------------------------------------------- dibujo
    def _start_liquid(self) -> QColor | None:
        liq = [it.color for it in self._items if it.state == "liquid"]
        if not liq:
            return None
        r = sum(c.red() for c in liq) / len(liq)
        g = sum(c.green() for c in liq) / len(liq)
        b = sum(c.blue() for c in liq) / len(liq)
        return QColor(round(r), round(g), round(b))

    def paintEvent(self, ev) -> None:
        t = th.current()
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        phase, prog = self._progress() if self._anim else ("idle", 0.0)
        shake = QPointF()
        if self._anim == "explosion" and phase == "effect" and prog < 0.3:
            amp = 7 * (1 - prog / 0.3)
            shake = QPointF(random.uniform(-amp, amp), random.uniform(-amp, amp))
        p.translate(shake)
        c, r, neck = self._geo()
        path = self._flask_path()

        # sombra en la mesa
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 40))
        p.drawEllipse(QPointF(c.x(), c.y() + r + 8), r * 0.85, 7)

        # contenido
        start_liq = self._start_liquid()
        f = 0.0
        if self._anim and phase != "stir" and not self._fizzle:
            f = 1.0 if phase == "done" or self._done else min(1.0, prog * (0.6 if self._anim == "lento" else 1.2))
        p.save()
        p.setClipPath(path)
        level = c.y() - r * 0.15
        liq = start_liq
        # si había líquido, el líquido toma el color final; si no, el producto aparece según su estado
        sediment = None
        if f > 0 and self._final is not None:
            if start_liq is not None:
                liq = th.mix(start_liq, self._final, f)
                if self._anim == "precipitado":
                    sediment = QColor(self._fx)
            elif self._final_state == "liquid":
                liq = QColor(self._final)
                level = c.y() + r - (r * 0.85) * f
            else:
                sediment = QColor(self._final)
        if liq is not None:
            if self._anim and phase == "stir":
                wob = math.sin(prog * math.pi * 6) * 5
            elif self._anim == "espuma" and phase == "effect":
                wob = math.sin(prog * 40) * 2
            else:
                wob = 0.0
            lp = QPainterPath()
            lp.moveTo(c.x() - r - 2, level + wob)
            lp.cubicTo(c.x() - r / 2, level - wob, c.x() + r / 2, level + wob, c.x() + r + 2, level - wob)
            lp.lineTo(c.x() + r + 2, c.y() + r + 2)
            lp.lineTo(c.x() - r - 2, c.y() + r + 2)
            lp.closeSubpath()
            fill = QColor(liq)
            fill.setAlpha(205)
            p.setBrush(fill)
            p.drawPath(lp)
            p.setBrush(QColor(255, 255, 255, 50))
            p.drawRect(QRectF(c.x() - r, level - 2, 2 * r, 3))
        # sólidos: granos en el fondo (se gastan al reaccionar)
        solids = [it for it in self._items if it.state == "solid"]
        fade_solids = f if self._anim not in (None, "nada") else 0.0
        if solids and fade_solids < 1:
            for i, (gx, gy, gs) in enumerate(self._grains):
                it = solids[i % len(solids)]
                col = QColor(it.color)
                col.setAlphaF(1 - fade_solids)
                p.setBrush(col)
                p.setPen(QPen(QColor(0, 0, 0, int(60 * (1 - fade_solids))), 1))
                rr = r * gs * (1 - 0.5 * fade_solids)
                p.drawEllipse(QPointF(c.x() + gx * r * 0.85, c.y() + gy * r * 0.92 - rr), rr, rr * 0.8)
        # producto sólido (o precipitado) que se asienta
        if sediment is not None:
            h = r * (0.18 if start_liq is not None else 0.32) * f
            col = sediment
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            p.drawRect(QRectF(c.x() - r, c.y() + r - h, 2 * r, h + 2))
            p.setBrush(QColor(255, 255, 255, 40))
            p.drawRect(QRectF(c.x() - r, c.y() + r - h, 2 * r, 2))
        # gases: bruma tenue en la parte de arriba
        gases = [it for it in self._items if it.state == "gas"]
        gas_alpha = (1 - f) if self._anim not in (None, "nada") else 1.0
        for i, it in enumerate(gases):
            col = QColor(it.color)
            g = QRadialGradient(QPointF(c.x() + (i - (len(gases) - 1) / 2) * r * 0.5, c.y() - r * 0.45), r * 0.9)
            col.setAlphaF(0.32 * gas_alpha)
            g.setColorAt(0, col)
            col2 = QColor(col)
            col2.setAlpha(0)
            g.setColorAt(1, col2)
            p.setBrush(g)
            p.setPen(Qt.NoPen)
            p.drawRect(QRectF(c.x() - r, neck.top(), 2 * r, c.y() - neck.top()))
        if self._final is None and f >= 1 and self._anim not in (None, "nada"):
            col = QColor(self._fx)
            col.setAlphaF(0.12)
            p.setBrush(col)
            p.drawRect(QRectF(c.x() - r, neck.top(), 2 * r, 2 * r + neck.height()))
        # resplandor (llama, brillo, explosión)
        if self._anim in ("brillo", "llama", "explosion") and phase == "effect":
            k = (0.55 + 0.45 * math.sin(prog * 30)) if self._anim == "brillo" else 0.5
            k *= 1 - max(0.0, prog - 0.75) / 0.25
            glow = QColor("#fff4ee" if self._anim == "brillo" else self._fx)
            gr = QRadialGradient(QPointF(c.x(), c.y() - r * 0.1), r * 1.05)
            glow.setAlphaF(0.85 * k)
            gr.setColorAt(0, glow)
            g2 = QColor(glow)
            g2.setAlpha(0)
            gr.setColorAt(1, g2)
            p.setBrush(gr)
            p.drawRect(QRectF(c.x() - r, neck.top(), 2 * r, 2 * r + neck.height()))
        p.restore()

        # halo afuera del vidrio: la luz enceguecedora del magnesio o la llama se ve también sobre la mesa
        if self._anim in ("brillo", "llama") and phase == "effect":
            k = 1 - max(0.0, prog - 0.7) / 0.3
            if self._anim == "brillo":
                k *= 0.75 + 0.25 * math.sin(prog * 34)
                core, rim = QColor("#fffaf6"), QColor("#f0a070")
            else:
                k *= 0.55
                core, rim = QColor(self._fx).lighter(130), QColor(self._fx)
            halo = QRadialGradient(QPointF(c.x(), c.y() - r * 0.15), r * 1.9)
            core.setAlphaF(0.95 * k)
            rim.setAlphaF(0.35 * k)
            end = QColor(rim)
            end.setAlpha(0)
            halo.setColorAt(0, core)
            halo.setColorAt(0.45, rim)
            halo.setColorAt(1, end)
            p.setBrush(halo)
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(c.x(), c.y() - r * 0.15), r * 1.9, r * 1.9)

        # vidrio
        ink = QColor(t.text)
        ink.setAlpha(170)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(ink, 2.4))
        p.drawPath(path)
        lip = QRectF(neck.left() - 5, neck.top() - 3, neck.width() + 10, 7)
        p.setBrush(QColor(t.surface))
        p.drawRoundedRect(lip, 3, 3)
        p.setPen(QPen(QColor(255, 255, 255, 150), 3, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(QRectF(c.x() - r * 0.78, c.y() - r * 0.78, r * 1.56, r * 1.56), 120 * 16, 45 * 16)
        p.drawLine(QPointF(neck.left() + 6, neck.top() + 12), QPointF(neck.left() + 6, neck.bottom() - 6))

        # etiqueta de papel pegada al matraz
        if self._label:
            f_ = QFont(self.font())
            f_.setPixelSize(th.px(14))
            f_.setWeight(QFont.DemiBold)
            p.setFont(f_)
            fm = p.fontMetrics()
            tw = min(fm.horizontalAdvance(self._label) + 22, r * 1.7)
            lab = QRectF(c.x() - tw / 2, c.y() - r * 0.38, tw, fm.height() + 10)
            p.setPen(QPen(QColor(t.border), 1))
            p.setBrush(QColor(t.surface))
            p.drawRoundedRect(lab, 4, 4)
            p.setPen(QColor(t.text))
            p.drawText(lab, Qt.AlignCenter, fm.elidedText(self._label, Qt.ElideRight, int(tw - 12)))

        # partículas (afuera del vidrio también)
        for x, y, _vx, _vy, life, maxlife, size, col, _g, kind in self._parts:
            k = life / maxlife
            col = QColor(col)
            if kind == "bubble":
                p.setBrush(Qt.NoBrush)
                col.setAlpha(int(170 * k))
                p.setPen(QPen(col, 1.2))
                p.drawEllipse(QPointF(x, y), size, size)
                continue
            p.setPen(Qt.NoPen)
            if kind == "flame":
                hot = th.mix(QColor("#ffd3b8"), col, 1 - k)
                hot = th.mix(hot, QColor("#7a1a10"), max(0.0, 0.6 - k))
                hot.setAlphaF(min(1.0, k * 1.4) * 0.9)
                p.setBrush(hot)
                s = size * (0.4 + 0.6 * k)
                p.drawEllipse(QPointF(x, y), s * 0.75, s)
            elif kind == "smoke":
                col.setAlphaF(0.45 * k)
                p.setBrush(col)
                s = size * (2.2 - 1.2 * k)
                p.drawEllipse(QPointF(x, y), s, s)
            elif kind == "foam":
                col.setAlphaF(min(1.0, k * 2))
                p.setBrush(col)
                p.setPen(QPen(QColor(0, 0, 0, 40), 1))
                p.drawEllipse(QPointF(x, y), size, size * 0.8)
            elif kind == "spark":
                col.setAlphaF(k)
                p.setPen(QPen(col, size, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(x, y), QPointF(x - _vx * 2, y - _vy * 2))
            else:  # grain (precipitado que cae)
                col.setAlphaF(min(1.0, 0.3 + k))
                p.setBrush(col)
                p.drawEllipse(QPointF(x, y), size, size)

        # destello de la explosión
        if self._anim == "explosion" and phase == "effect" and prog < 0.14:
            a = 1 - prog / 0.14
            g = QRadialGradient(QPointF(c.x(), c.y() - r * 0.2), max(self.width(), self.height()) * 0.7)
            g.setColorAt(0, QColor(255, 244, 236, int(255 * a)))
            g.setColorAt(0.5, QColor(232, 116, 42, int(150 * a)))
            g.setColorAt(1, QColor(232, 116, 42, 0))
            p.resetTransform()
            p.setBrush(g)
            p.setPen(Qt.NoPen)
            p.drawRect(self.rect())

        p.end()
