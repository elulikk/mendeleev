"""Vista «Átomo»: núcleo con protones y neutrones, y electrones girando en sus capas (modelo de Bohr).

Se dibuja con QPainter (proyección en perspectiva + orden por profundidad) y esferitas pre-renderizadas:
hasta el uranio (238 nucleones + 92 electrones) son ~330 `drawPixmap` por cuadro, que no pesan. El
núcleo se arma una sola vez por isótopo (`core.atom.pack_nucleus`, memoizado).
"""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QCheckBox, QComboBox, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget

from ...core import atom as A
from .. import settings as st
from .. import theme as th

PHYS_KEY = "viewer3d/ver_fisica"   # el desplegable «Ver la física» recuerda si lo abriste
CLOUD_KEY = "viewer3d/nubes"       # «Ver las nubes» en vez de las órbitas de Bohr (se recuerda)
PROTON = QColor("#d6453a")
NEUTRON = QColor("#9aa1ab")
ELECTRON = QColor("#3fa7f0")
# nubes por tipo de orbital (nada de amarillo): s celeste, p magenta, d verde, f violeta
CLOUD_COLORS = (QColor("#3fa7f0"), QColor("#d65bd0"), QColor("#3cc48e"), QColor("#8f7cf4"), QColor("#9aa1ab"))
CLOUD_NAMES = ("s", "p", "d", "f", "g")
ELECTRON_R = 0.026
SPRITE = 96
YAW0, PITCH0, ZOOM0 = 0.6, 0.38, 1.0
PERSP = 4.2
_SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def _sphere_sprite(c: QColor, glow: bool = False) -> QPixmap:
    """Esferita sombreada (luz arriba a la izquierda), con un halo suave si es un electrón."""
    pm = QPixmap(SPRITE, SPRITE)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    s = float(SPRITE)
    r = s * (0.30 if glow else 0.48)
    cx = cy = s / 2
    if glow:
        halo = QRadialGradient(cx, cy, s / 2)
        h = QColor(c)
        h.setAlpha(110)
        halo.setColorAt(0.0, h)
        h.setAlpha(0)
        halo.setColorAt(1.0, h)
        p.setPen(Qt.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QRectF(0, 0, s, s))
    g = QRadialGradient(QPointF(cx, cy), r, QPointF(cx - r * 0.38, cy - r * 0.42))
    g.setColorAt(0.0, c.lighter(175))
    g.setColorAt(0.35, c.lighter(115))
    g.setColorAt(0.85, c.darker(150))
    g.setColorAt(1.0, c.darker(230))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawEllipse(QPointF(cx, cy), r, r)
    p.end()
    return pm


def _rot_y(v, a):
    c, s = math.cos(a), math.sin(a)
    return (c * v[0] + s * v[2], v[1], -s * v[0] + c * v[2])


def _rot_x(v, a):
    c, s = math.cos(a), math.sin(a)
    return (v[0], c * v[1] - s * v[2], s * v[1] + c * v[2])


class AtomCanvas(QWidget):
    """Arrastrá para rotar, rueda para acercar, doble clic para reiniciar."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(360, 300)
        self.setCursor(Qt.OpenHandCursor)
        self._e: dict | None = None
        self._iso = A.Isotope(1, 0)
        self._nuc: tuple = ()
        self._shells: list[int] = []
        self._radii: list[float] = []
        self._clouds = False
        self._cloud: tuple = ()
        self._yaw, self._pitch, self._zoom = YAW0, PITCH0, ZOOM0
        self._auto = True
        self._speed = 1.0
        self._t = 0.0
        self._last = time.monotonic()
        self._drag: QPointF | None = None
        self._frozen = False
        self._bg_top, self._bg_bot = QColor("#161a22"), QColor("#0d0f14")
        self._ring = QColor(150, 160, 180)
        self._text, self._muted = QColor("#eef1f7"), QColor("#9aa3b5")
        self._sprites = {"p": _sphere_sprite(PROTON), "n": _sphere_sprite(NEUTRON),
                         "e": _sphere_sprite(ELECTRON, glow=True)}
        self._tick = QTimer(self, interval=16, timeout=self._on_tick)

    # ------------------------------------------------------------ API
    def set_element(self, e: dict, a: int | None = None) -> None:
        """Elemento e isótopo (número másico `a`; sin `a`, el típico)."""
        self._e = e
        self._iso = A.isotope(e, a)
        self._nuc = A.pack_nucleus(self._iso.z, self._iso.n)
        self._shells = A.shells(e)
        self._radii = A.shell_radii(len(self._shells), A.nucleus_radius(self._iso.a))
        self._cloud = A.cloud(e, self._radii) if self._clouds else ()
        self.update()

    def set_clouds(self, on: bool) -> None:
        """Nubes de probabilidad (orbitales) en vez de las órbitas con electrones."""
        self._clouds = on
        self._cloud = A.cloud(self._e, self._radii) if (on and self._e) else ()
        self._sync_timer()
        self.update()

    def set_colors(self, top: QColor, bottom: QColor, ring: QColor, text: QColor, muted: QColor) -> None:
        self._bg_top, self._bg_bot, self._ring, self._text, self._muted = top, bottom, ring, text, muted
        self.update()

    def set_speed(self, mult: float) -> None:
        self._speed = mult
        self._sync_timer()

    def set_auto_rotate(self, on: bool) -> None:
        self._auto = on
        self._sync_timer()

    def reset_view(self) -> None:
        self._yaw, self._pitch, self._zoom = YAW0, PITCH0, ZOOM0
        self.update()

    def freeze(self, t: float) -> None:
        """Congela la animación en el instante `t` (capturas reproducibles)."""
        self._frozen, self._t = True, t
        self._tick.stop()
        self.update()

    def running(self) -> bool:
        return self._tick.isActive()

    # ------------------------------------------------------------ animación
    def _sync_timer(self) -> None:
        moving = self._auto or (self._speed > 0 and not self._clouds)
        want = self.isVisible() and not self._frozen and moving
        if want and not self._tick.isActive():
            self._last = time.monotonic()
            self._tick.start()
        elif not want:
            self._tick.stop()

    def _on_tick(self) -> None:
        now = time.monotonic()
        dt = min(0.1, now - self._last)
        self._last = now
        self._t += dt * self._speed
        if self._auto and self._drag is None:
            self._yaw += dt * 0.18
        self.update()

    def showEvent(self, ev) -> None:
        super().showEvent(ev)
        self._sync_timer()

    def hideEvent(self, ev) -> None:
        super().hideEvent(ev)
        self._tick.stop()

    # ------------------------------------------------------------ pintura
    def _project(self, v, cx: float, cy: float, f: float):
        w = _rot_x(_rot_y(v, self._yaw), self._pitch)
        k = PERSP / (PERSP - w[2])
        return cx + w[0] * f * k, cy - w[1] * f * k, w[2], k

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        W, H = self.width(), self.height()
        bg = QLinearGradient(0, 0, 0, H)
        bg.setColorAt(0, self._bg_top)
        bg.setColorAt(1, self._bg_bot)
        p.fillRect(self.rect(), bg)
        if not self._e:
            return
        cx, cy = W / 2, H / 2 + 6
        f = min(W, H) * 0.40 * self._zoom

        # glow suave detrás del núcleo
        nr = A.nucleus_radius(self._iso.a) or A.NUCLEON_R
        glow = QRadialGradient(QPointF(cx, cy), f * nr * 3.2)
        gc = QColor(PROTON)
        gc.setAlpha(60)
        glow.setColorAt(0, gc)
        gc.setAlpha(0)
        glow.setColorAt(1, gc)
        p.setPen(Qt.NoPen)
        p.setBrush(glow)
        p.drawEllipse(QPointF(cx, cy), f * nr * 3.2, f * nr * 3.2)

        if self._clouds:
            self._paint_clouds(p, cx, cy, f)
            self._paint_labels(p, W, H)
            return

        # órbitas (partidas en atrás / adelante) y electrones
        back, front, spheres = [], [], []
        e_size = ELECTRON_R * (1.0 if self._iso.z <= 20 else max(0.7, 1.0 - (self._iso.z - 20) / 240))
        for i, (r, count) in enumerate(zip(self._radii, self._shells)):
            tx, ty = A.shell_tilt(i)

            def world(ang, r=r, tx=tx, ty=ty):
                return _rot_y(_rot_x((r * math.cos(ang), 0.0, r * math.sin(ang)), tx), ty)

            seg = 96
            pts = [self._project(world(2 * math.pi * k / seg), cx, cy, f) for k in range(seg + 1)]
            for a, b in zip(pts, pts[1:]):
                (front if a[2] + b[2] > 0 else back).append((a, b))
            if count:
                phase = self._t * A.shell_speed(i) * 2 * math.pi + i * 0.7
                for j in range(count):
                    sx, sy, sz, k = self._project(world(phase + 2 * math.pi * j / count), cx, cy, f)
                    spheres.append((sz, "e", sx, sy, e_size * f * k * 2.6))
        for x, y, z, is_p in self._nuc:
            sx, sy, sz, k = self._project((x, y, z), cx, cy, f)
            spheres.append((sz, "p" if is_p else "n", sx, sy, A.NUCLEON_R * f * k * 1.06))

        ring = QColor(self._ring)
        pen = QPen(ring, 1.3)
        pen.setCapStyle(Qt.RoundCap)

        def rings(segs, alpha):
            ring.setAlpha(alpha)
            pen.setColor(ring)
            p.setPen(pen)
            for a, b in segs:
                p.drawLine(QPointF(a[0], a[1]), QPointF(b[0], b[1]))

        rings(back, 55)
        spheres.sort(key=lambda s: s[0])
        for _, kind, sx, sy, rad in spheres:
            p.drawPixmap(QRectF(sx - rad, sy - rad, 2 * rad, 2 * rad), self._sprites[kind], QRectF(0, 0, SPRITE, SPRITE))
        rings(front, 120)
        self._paint_labels(p, W, H)

    def _paint_clouds(self, p: QPainter, cx: float, cy: float, f: float) -> None:
        """Puntos de las nubes partidos en atrás / adelante del núcleo, más tenues los de atrás."""
        cy_, sy_ = math.cos(self._yaw), math.sin(self._yaw)
        cp, sp = math.cos(self._pitch), math.sin(self._pitch)
        groups: dict[tuple[int, int, bool, bool], list[QPointF]] = {}
        for x, y, z, l, m, core in self._cloud:
            x1, z1 = cy_ * x + sy_ * z, -sy_ * x + cy_ * z      # = _rot_y
            y2, z2 = cp * y - sp * z1, sp * y + cp * z1        # = _rot_x
            k = PERSP / (PERSP - z2)
            groups.setdefault((l, m % 3, core, z2 > 0), []).append(QPointF(cx + x1 * f * k, cy - y2 * f * k))
        width = max(2.0, min(4.0, 2.8 * self._zoom ** 0.5))
        light = self._bg_top.lightness() > 128
        shade = (lambda c: c, lambda c: c.darker(135), lambda c: c.lighter(135))   # un tono por orbital

        def draw(front: bool) -> None:
            for (l, v, core, fr), pts in groups.items():
                if fr != front:
                    continue
                c = shade[v](QColor(CLOUD_COLORS[min(l, len(CLOUD_COLORS) - 1)]))
                if light:
                    c = c.darker(118)
                a = (200 if front else 95) if not core else (70 if front else 35)
                if l == 0 and not core:
                    a = a * 3 // 4          # la bola s, un poco más tenue: deja ver las formas

                c.setAlpha(a)
                pen = QPen(c, width * (0.8 if core else 1.0))
                pen.setCapStyle(Qt.RoundCap)
                p.setPen(pen)
                p.drawPoints(pts)

        draw(False)
        spheres = []
        for x, y, z, is_p in self._nuc:
            sx, sy, sz, k = self._project((x, y, z), cx, cy, f)
            spheres.append((sz, "p" if is_p else "n", sx, sy, A.NUCLEON_R * f * k * 1.06))
        spheres.sort(key=lambda s: s[0])
        for _, kind, sx, sy, rad in spheres:
            p.drawPixmap(QRectF(sx - rad, sy - rad, 2 * rad, 2 * rad), self._sprites[kind], QRectF(0, 0, SPRITE, SPRITE))
        draw(True)

    def _paint_labels(self, p: QPainter, W: int, H: int) -> None:
        e, iso = self._e, self._iso
        font = QFont(self.font())
        font.setPixelSize(th.px(17))
        font.setWeight(QFont.Bold)
        p.setFont(font)
        p.setPen(self._text)
        p.drawText(QRectF(16, 12, W - 32, 26), Qt.AlignLeft | Qt.AlignVCenter, f"{e['name']}-{iso.a}")
        font.setPixelSize(th.px(11.5))
        font.setWeight(QFont.Normal)
        p.setFont(font)
        p.setPen(self._muted)
        p.drawText(QRectF(16, 38, W - 32, 20), Qt.AlignLeft | Qt.AlignVCenter,
                   f"{iso.z} protones · {iso.n} neutrones · {iso.z} electrones")
        p.drawText(QRectF(16, 58, W - 32, 20), Qt.AlignLeft | Qt.AlignVCenter,
                   "Electrones por capa: " + " · ".join(str(c) for c in self._shells))
        # leyenda abajo a la izquierda
        x, y = 16.0, H - 26.0
        items = [("p", "Protón"), ("n", "Neutrón")]
        if self._clouds:
            present = sorted({l for _, l, _ in A.subshells(e)} if e else set())
            items += [(l, f"Nube {CLOUD_NAMES[l]}") for l in present]
        else:
            items.append(("e", "Electrón"))
        for kind, label in items:
            if isinstance(kind, int):
                c = QColor(CLOUD_COLORS[min(kind, len(CLOUD_COLORS) - 1)])
                p.setPen(Qt.NoPen)
                for dx, dy, a in ((0, 0, 200), (-4, -3, 120), (4, -2, 120), (-3, 4, 120), (4, 3, 90)):
                    c.setAlpha(a)
                    p.setBrush(c)
                    p.drawEllipse(QPointF(x + 6.5 + dx, y + dy), 1.7, 1.7)
            else:
                d = 22 if kind == "e" else 13
                p.drawPixmap(QRectF(x + (13 - d) / 2, y - d / 2, d, d), self._sprites[kind], QRectF(0, 0, SPRITE, SPRITE))
            p.setPen(self._muted)
            p.drawText(QRectF(x + 19, y - 10, 90, 20), Qt.AlignLeft | Qt.AlignVCenter, label)
            x += 19 + p.fontMetrics().horizontalAdvance(label) + 18

    # ------------------------------------------------------------ mouse
    def mousePressEvent(self, ev) -> None:
        self._drag = ev.position()
        self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, ev) -> None:
        if self._drag is None:
            return
        d = ev.position() - self._drag
        self._drag = ev.position()
        self._yaw += d.x() * 0.009
        self._pitch = max(-1.45, min(1.45, self._pitch + d.y() * 0.007))
        self.update()

    def mouseReleaseEvent(self, ev) -> None:
        self._drag = None
        self.setCursor(Qt.OpenHandCursor)

    def mouseDoubleClickEvent(self, ev) -> None:
        self.reset_view()

    def wheelEvent(self, ev) -> None:
        self._zoom = max(0.5, min(3.5, self._zoom * (1.1 ** (ev.angleDelta().y() / 120.0))))
        self.update()
        ev.accept()


class AtomView(QWidget):
    """Canvas + controles (velocidad, girar solo) + explicación simple con «Ver la física» desplegable."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._e: dict | None = None
        self._chosen: dict[int, int] = {}     # isótopo elegido por elemento (z → A), mientras dure la sesión
        self.canvas = AtomCanvas(self)

        self.bar = QWidget(self)
        rows = QVBoxLayout(self.bar)        # arriba qué átomo ves (isótopo, nubes); abajo cómo se mueve
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setSpacing(6)
        top, bl = QHBoxLayout(), QHBoxLayout()
        for r in (top, bl):
            r.setContentsMargins(0, 0, 0, 0)
            r.setSpacing(8)
            rows.addLayout(r)
        self.iso_label = QLabel("Isótopo")
        self.iso = QComboBox()
        self.iso.setToolTip("Mismo elemento con más o menos neutrones: elegí cuál ver")
        self.iso.setMinimumContentsLength(34)
        self.iso.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.iso.currentIndexChanged.connect(self._on_iso)
        self.speed_label = QLabel("Velocidad de los electrones")
        self.speed = QSlider(Qt.Horizontal)
        self.speed.setRange(0, 300)
        self.speed.setValue(100)
        self.speed.setFixedWidth(170)
        self.speed.setToolTip("Del todo a la izquierda, los electrones se quedan quietos")
        self.speed.valueChanged.connect(lambda v: self.canvas.set_speed(v / 100.0))
        self.clouds = QCheckBox("Ver las nubes")
        self.clouds.setToolTip("Cómo son de verdad: nubes donde es probable encontrar cada electrón (orbitales s, p, d, f)")
        self.clouds.setChecked(st.get_bool(CLOUD_KEY, False))
        self.clouds.toggled.connect(self._on_clouds)
        self.auto = QCheckBox("Girar solo")
        self.auto.setChecked(True)
        self.auto.toggled.connect(self.canvas.set_auto_rotate)
        self.reset = QPushButton("Reiniciar vista")
        self.reset.clicked.connect(self.canvas.reset_view)
        top.addWidget(self.iso_label)
        top.addWidget(self.iso)
        top.addStretch(1)
        top.addWidget(self.clouds)
        bl.addWidget(self.speed_label)
        bl.addWidget(self.speed)
        bl.addStretch(1)
        bl.addWidget(self.auto)
        bl.addWidget(self.reset)

        self.text = QLabel(self)
        self.text.setWordWrap(True)
        self.text.setTextFormat(Qt.RichText)
        self.text.linkActivated.connect(self._on_link)

        self.hint = QLabel("Arrastrá para rotar · Rueda para acercar · Doble clic para reiniciar")
        self.hint.setAlignment(Qt.AlignCenter)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addWidget(self.canvas, 1)
        lay.addWidget(self.hint)
        lay.addWidget(self.bar)
        lay.addWidget(self.text)
        self.canvas.set_clouds(self.clouds.isChecked())
        self._sync_speed()
        self.set_theme(th.current())

    # ------------------------------------------------------------ API de vista
    def set_element(self, e: dict, t_k: float) -> None:
        if self._e is not e:
            self._e = e
            typical = A.isotope(e).a
            a = self._chosen.get(e["z"], typical)
            self._fill_isotopes(e, typical, a)
            self.canvas.set_element(e, a)
            self._render_text()

    def set_isotope(self, a: int) -> None:
        """Muestra el isótopo de número másico `a` del elemento actual (si está en la lista)."""
        i = self.iso.findData(a)
        if i >= 0:
            self.iso.setCurrentIndex(i)   # dispara _on_iso

    def _fill_isotopes(self, e: dict, typical: int, a: int) -> None:
        opts = A.isotope_options(e["z"], typical)
        self.iso.blockSignals(True)
        self.iso.clear()
        for n in opts:
            tag = A.isotope_tag(n)
            short = "estable" if tag.startswith("estable") else tag.split(" · ")[1].replace("vida media ", "dura ")
            self.iso.addItem(f"{e['name']}-{n.a}  ·  {short}", n.a)
            self.iso.setItemData(self.iso.count() - 1, tag[0].upper() + tag[1:], Qt.ToolTipRole)
        if self.iso.findData(a) < 0 and a == typical:
            self.iso.insertItem(0, f"{e['name']}-{a}", a)   # sin datos del núcleo: igual se muestra
        self.iso.setCurrentIndex(max(0, self.iso.findData(a)))
        self.iso.setEnabled(self.iso.count() > 1)
        self.iso.blockSignals(False)

    def _on_iso(self, i: int) -> None:
        a = self.iso.itemData(i)
        if self._e is None or a is None:
            return
        self._chosen[self._e["z"]] = int(a)
        self.canvas.set_element(self._e, int(a))
        self._render_text()

    def set_theme(self, t) -> None:
        self._t = t
        top = QColor(t.surface_alt) if t.dark else QColor(t.surface)
        self.canvas.set_colors(top, QColor(t.window), QColor(t.text_muted), QColor(t.text), QColor(t.text_muted))
        self.hint.setStyleSheet(th.qss(f"color:{t.text_faint}; font-size:9pt;"))
        self.text.setStyleSheet(th.qss(f"color:{t.text}; font-size:10pt;"))
        self.bar.setStyleSheet(th.qss(f"QLabel, QCheckBox {{ color:{t.text_muted}; }}"))
        self._render_text()

    def set_clouds(self, on: bool) -> None:
        self.clouds.setChecked(on)   # dispara _on_clouds si cambia

    def _on_clouds(self, on: bool) -> None:
        st.put(CLOUD_KEY, on)
        self.canvas.set_clouds(on)
        self._sync_speed()
        self._render_text()

    def _sync_speed(self) -> None:
        on = self.clouds.isChecked()
        self.speed.setEnabled(not on)
        self.speed_label.setEnabled(not on)

    def shutdown(self) -> None:
        self.canvas._tick.stop()

    # ------------------------------------------------------------ explicación
    def _render_text(self) -> None:
        e = self._e
        if not e:
            return
        t = self._t
        iso = self.canvas._iso
        name = e["name"]
        outer = A.shells(e)[-1]
        el = "electrón" if outer == 1 else "electrones"
        simple = (
            f"En el centro está el <b>núcleo</b>: una pelotita apretada de <b style='color:{PROTON.name()}'>"
            f"protones</b> y <b style='color:{NEUTRON.darker(115).name()}'>neutrones</b>. Alrededor giran los "
            f"<b style='color:{ELECTRON.name()}'>electrones</b>, cada uno en su pista, como autitos en una "
            f"pista con varios carriles. El {name.lower()} tiene "
            f"<b>{iso.z} protones</b>: ese número es su DNI, lo que lo hace {name.lower()} y no otra cosa. "
            f"En la pista de más afuera tiene {outer} {el}: son los que se juntan con otros átomos para "
            "formar cosas.")
        if self.clouds.isChecked():
            simple = (
                f"En el centro está el <b>núcleo</b>, con sus <b style='color:{PROTON.name()}'>protones</b> y "
                f"<b style='color:{NEUTRON.darker(115).name()}'>neutrones</b>. Los electrones, en realidad, no "
                "andan por pistas: se mueven tan rápido que nunca sabés dónde está cada uno, como las aspas de un "
                "ventilador prendido, que se ven como una mancha. Estas <b>nubes</b> muestran dónde es más "
                "probable encontrarlos: donde hay más puntitos, más seguido anda un electrón por ahí. Cada nube "
                f"tiene su forma: las <b style='color:{CLOUD_COLORS[0].name()}'>s</b> son bolas, las "
                f"<b style='color:{CLOUD_COLORS[1].name()}'>p</b> parecen globos atados de a dos, las "
                f"<b style='color:{CLOUD_COLORS[2].name()}'>d</b> tréboles y las "
                f"<b style='color:{CLOUD_COLORS[3].name()}'>f</b> flores más complicadas. El {name.lower()} "
                f"tiene <b>{iso.z} electrones</b> repartidos en estas nubes.")
        simple += " " + self._isotope_sentence(e, iso)
        open_ = st.get_bool(PHYS_KEY, False)
        arrow = "▾ Ocultar la física" if open_ else "▸ Ver la física"
        parts = [f"<p style='margin:0'>{simple}</p>",
                 f"<p style='margin:8px 0 0 0'><a href='toggle:fisica' style='color:{t.accent}; "
                 f"text-decoration:none; font-weight:700'>{arrow}</a>"
                 + ("" if open_ else f" <span style='color:{t.text_faint}'>· modelo, escala y "
                    "configuración</span>") + "</p>"]
        if open_:
            cfg = " ".join(_sup(o) for o in (e.get("electron_config_full") or "").split())
            sup_a = str(iso.a).translate(_SUP)
            parts.append(
                f"<p style='margin:6px 0 0 0; color:{t.text_muted}'>"
                + (f"<b>Orbitales</b>: cada nube es |ψ|², la probabilidad de encontrar al electrón (Schrödinger, "
                   f"1926). La forma sale de la parte angular (l = 0, 1, 2, 3 → s, p, d, f; 1, 3, 5 y 7 orbitales "
                   f"con 2 electrones cada uno); el tamaño, de la capa n. Dibujo aproximado: el radio sigue "
                   f"las órbitas de la vista y no muestra los nodos radiales. Se llenan con la regla de Hund."
                   if self.clouds.isChecked() else
                   f"<b>Modelo de Bohr</b> (1913): sirve para entender, pero los electrones no giran en "
                   f"círculos; están repartidos en nubes de probabilidad llamadas <i>orbitales</i> (s, p, d, f). "
                   f"Tildá «Ver las nubes» para verlas.") +
                f"<br><b>Isótopo:</b> {sup_a}{e['symbol']} — A = Z + N = {iso.z} + {iso.n} = {iso.a}"
                f"{self._isotope_detail(e, iso)}."
                f"<br><b>Configuración:</b> {cfg or '—'}"
                f"<br><b>Fuera de escala:</b> el átomo es unas 10.000 a 100.000 veces más grande que su núcleo; "
                f"si el núcleo fuera una bolita de 1 cm, el átomo sería como una cancha de fútbol. "
                f"Casi todo el átomo es vacío.</p>")
        self.text.setText("".join(parts))

    def _nuclide(self, iso):
        from ...core import decay as dk
        return dk.nuclide(iso.z, iso.a)

    def _isotope_sentence(self, e: dict, iso) -> str:
        """Una frase simple sobre el isótopo que se está viendo."""
        name = e["name"]
        nuc = self._nuclide(iso)
        ne = "neutrón" if iso.n == 1 else "neutrones"
        s = (f"Este es el <b>{name.lower()}-{iso.a}</b>, con <b>{iso.n} {ne}</b>. Un mismo elemento puede "
             "venir con más o menos neutrones, como hermanos que se parecen pero pesan distinto: son sus "
             "<b>isótopos</b>, y podés elegir otro en «Isótopo».")
        if nuc is not None and nuc.radioactive:
            s += (" Este es <b>radiactivo</b>: su núcleo está desparejo y, tarde o temprano, se rompe solo "
                  f"(la mitad de los átomos se rompe en {_dk_duration(nuc.half_life)}).")
        elif nuc is not None and nuc.stable and nuc.abundance:
            s += " Este es <b>estable</b>: su núcleo dura para siempre."
        return s

    def _isotope_detail(self, e: dict, iso) -> str:
        nuc = self._nuclide(iso)
        typ = " (el más cercano a la masa atómica)" if iso.a == A.isotope(e).a else ""
        if nuc is None:
            return typ
        tag = A.isotope_tag(nuc)
        main = nuc.main_mode() if nuc.radioactive else None
        if main is not None:
            tag += f" · decae por {main.long.lower()}"
        return f"{typ}; {tag}"

    def _on_link(self, url: str) -> None:
        if url == "toggle:fisica":
            st.put(PHYS_KEY, not st.get_bool(PHYS_KEY, False))
            self._render_text()


def _dk_duration(seconds: float) -> str:
    from ...core import decay as dk
    return dk.format_duration(seconds)


def _sup(orbital: str) -> str:
    """'4f14' → '4f¹⁴'."""
    i = 0
    while i < len(orbital) and orbital[i].isdigit():
        i += 1
    return orbital[: i + 1] + orbital[i + 1:].translate(_SUP)
